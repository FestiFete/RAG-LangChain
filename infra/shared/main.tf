# Couche « shared » : le registre d'images de l'agent, commun à dev et prod (ADR-0044, ADR-0080), et la CI (ADR-0056).
# Le compte n'est écrit nulle part : il est lu à l'exécution (ADR-0028, compte paramétré).

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  # Les rôles qui appellent Bedrock (Runtime, outils), en noms EXACTS (SEC-F12, ADR-0090) : un rôle d'un autre nom
  # (« rag-x-runtime ») ne peut pas appeler Bedrock, même créé sous la limite. Ce sont ceux que la couche account
  # protège (contrats agent et tools de chaque environnement) ; l'ancienne Lambda « api » est retirée (ADR-0089).
  bedrock_roles = flatten([for env in var.environments : ["${var.project}-${env}-runtime", "${var.project}-${env}-tools"]])
  # Les rôles que la CI déploie (P8.10, ADR-0087) : ceux qui appellent Bedrock, plus le BFF, la Gateway et le
  # testeur de la Gateway (dev seulement), que la limite tient à l'écart de Bedrock.
  ci_managed_roles = concat(local.bedrock_roles,
    flatten([for env in var.environments : ["${var.project}-${env}-bff", "${var.project}-${env}-gateway"]]),
  ["${var.project}-dev-gateway-tester"])
}

# Les images de l'agent sur AgentCore Runtime (P8.5c, ADR-0080) : un dépôt à part, mêmes règles (étiquettes
# immuables, analyse à l'envoi, chiffrement KMS). Pas de politique de dépôt : chaque Runtime tire l'image avec
# son propre rôle, qui n'a le droit de lire QUE ce dépôt.
module "agent_registry" {
  source = "../modules/container-registry"

  repository_name = "${var.project}-agent"
  max_image_count = var.max_image_count
}

# --- CI/CD : GitHub Actions par OIDC, sans clé stockée (ADR-0029, ADR-0056) ----------------------------------
# Plafond des rôles du projet créés par la CI (ADR-0060) : exactement les besoins des Lambda (agent, outils), de la
# Gateway et de ses appelants, et du Runtime de l'agent, rien d'autre.
# Les politiques de chaque rôle restreignent ensuite aux ressources précises (journal, index, profils…).
data "aws_iam_policy_document" "workload_boundary" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["arn:aws:logs:*:${local.account_id}:log-group:/aws/lambda/${var.project}-*"]
  }

  # Un Runtime AgentCore crée lui-même ses groupes de journaux, puis y écrit (P8.5c, ADR-0080), et y laisse écrire
  # X-Ray, pour ses traces (politique de ressource du groupe, P8.8, ADR-0085). Les Runtimes s'écrivent avec « _ »
  # (rag_dev_agent-<suffixe>).
  statement {
    sid = "RuntimeOwnLogs"
    actions = [
      "logs:CreateLogGroup", "logs:DescribeLogStreams", "logs:CreateLogStream", "logs:PutLogEvents",
      "logs:PutResourcePolicy",
    ]
    resources = ["arn:aws:logs:*:${local.account_id}:log-group:/aws/bedrock-agentcore/runtimes/${var.project}_*"]
  }

  # Le Runtime et le BFF envoient leurs traces à X-Ray (P8.8, ADR-0085) ; ces actions n'ont pas de ressource.
  statement {
    sid = "WriteTraces"
    actions = [
      "xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules", "xray:GetSamplingTargets",
    ]
    resources = ["*"]
  }

  # Le Runtime tire son image avec son propre rôle : les dépôts du projet seulement (le jeton n'a pas de ressource).
  statement {
    sid       = "PullProjectImages"
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = ["arn:aws:ecr:*:${local.account_id}:repository/${var.project}-*"]
  }
  statement {
    sid       = "GetRegistryToken"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  # Bedrock : seulement les rôles que le coupe-circuit protège (couche account : contrats agent, tools ;
  # P8.10, ADR-0087). Le BFF, la Gateway et le rôle testeur ne pourront jamais appeler un modèle, même si
  # leur politique le leur donnait : leur dépense échapperait au coupe-circuit.
  statement {
    sid     = "InvokeModels"
    actions = ["bedrock:InvokeModel"]
    resources = [
      "arn:aws:bedrock:*:${local.account_id}:inference-profile/*",
      "arn:aws:bedrock:*:${local.account_id}:application-inference-profile/*",
      "arn:aws:bedrock:*::foundation-model/*",
    ]

    condition {
      test     = "ArnLike"
      variable = "aws:PrincipalArn"
      values   = [for role in local.bedrock_roles : "arn:aws:iam::${local.account_id}:role/${role}"]
    }
  }

  # Le BFF filtre la question avec un guardrail Bedrock (C2, ADR-0096) : appliquer un guardrail du compte, et son
  # profil inter-régions (niveau STANDARD). L'ARN d'un guardrail porte un identifiant aléatoire, pas son nom :
  # le plafond tient donc au rôle appelant, comme pour les modèles. ApplyGuardrail n'appelle aucun modèle du compte.
  statement {
    sid     = "ApplyProjectGuardrails"
    actions = ["bedrock:ApplyGuardrail"]
    resources = [
      "arn:aws:bedrock:*:${local.account_id}:guardrail/*",
      "arn:aws:bedrock:*:${local.account_id}:guardrail-profile/*",
    ]

    condition {
      test     = "ArnLike"
      variable = "aws:PrincipalArn"
      values   = [for env in var.environments : "arn:aws:iam::${local.account_id}:role/${var.project}-${env}-bff"]
    }
  }

  # ListVectors : la Lambda d'outils lit un article PAR CLÉ (P8.1, ADR-0072) ; lecture seule dans tous les cas.
  statement {
    sid       = "ReadProjectVectors"
    actions   = ["s3vectors:QueryVectors", "s3vectors:GetVectors", "s3vectors:ListVectors"]
    resources = ["arn:aws:s3vectors:*:${local.account_id}:bucket/${var.project}-*"]
  }

  # La Gateway AgentCore invoque la Lambda d'outils avec son propre rôle (P8.2, ADR-0074) : les outils seulement.
  statement {
    sid       = "InvokeProjectTools"
    actions   = ["lambda:InvokeFunction"]
    resources = ["arn:aws:lambda:*:${local.account_id}:function:${var.project}-*-tools"]
  }

  # Le Runtime (P8.5) et, en dev, le rôle testeur appellent la Gateway (P8.3, ADR-0075). Lister et appeler les
  # outils : rien de plus ; la politique de ressource de chaque Gateway dit ensuite QUI, précisément.
  statement {
    sid       = "InvokeProjectGateways"
    actions   = ["bedrock-agentcore:InvokeGateway"]
    resources = ["arn:aws:bedrock-agentcore:*:${local.account_id}:gateway/${var.project}-*"]
  }

  # Le BFF appelle l'agent sur AgentCore Runtime (P8.6b, ADR-0082) : les Runtimes du projet (« rag_ ») et leurs endpoints.
  statement {
    sid       = "InvokeProjectRuntimes"
    actions   = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = ["arn:aws:bedrock-agentcore:*:${local.account_id}:runtime/${var.project}_*"]
  }

  # Le Runtime garde la conversation dans AgentCore Memory (P8.7, ADR-0084) : écrire, relire, effacer des événements.
  statement {
    sid       = "UseProjectMemories"
    actions   = ["bedrock-agentcore:CreateEvent", "bedrock-agentcore:ListEvents", "bedrock-agentcore:DeleteEvent"]
    resources = ["arn:aws:bedrock-agentcore:*:${local.account_id}:memory/${var.project}_*"]
  }

  # La Gateway consulte son moteur de politiques Cedar avant chaque appel d'outil (P8.4, ADR-0076). Les moteurs
  # s'écrivent avec « _ » (rag_dev_gateway-<suffixe>) : la Gateway, avec « - ».
  statement {
    sid     = "AuthorizeWithProjectPolicyEngines"
    actions = ["bedrock-agentcore:GetPolicyEngine", "bedrock-agentcore:AuthorizeAction", "bedrock-agentcore:PartiallyAuthorizeActions"]
    resources = [
      "arn:aws:bedrock-agentcore:*:${local.account_id}:policy-engine/${var.project}_*",
      "arn:aws:bedrock-agentcore:*:${local.account_id}:gateway/${var.project}-*",
    ]
  }

}

module "github_oidc" {
  source = "../modules/github-oidc"

  github_repository         = var.github_repository
  github_repository_ids     = var.github_repository_ids
  deploy_environments       = ["dev", "prod"] # environnements GitHub protégés (prod : approbation obligatoire)
  protected_parameter_paths = []              # plus aucun secret en SSM : LangFuse est retiré de la production (ADR-0089)
  # Ce qui contient des conversations (contenu en dev, ADR-0085) : interdit en lecture aux PR (P8.10, ADR-0087).
  content_log_group_patterns = ["/aws/bedrock-agentcore/*", "aws/spans*"] # agent, évaluations, Transaction Search
  content_bucket_patterns    = ["${var.project}-cloudtrail-*"]            # piste CloudTrail (couche account)

  workload_boundary_policy_json = data.aws_iam_policy_document.workload_boundary.json
  managed_role_name_patterns    = local.ci_managed_roles
  pass_role_services            = ["lambda.amazonaws.com", "bedrock-agentcore.amazonaws.com"] # Lambda, Runtime et Gateway
  protected_policy_arn_patterns = ["arn:aws:iam::${local.account_id}:policy/${var.project}-*-deny-bedrock"]
}

# --- Contrat inter-couches (ADR-0027) ---------------------------------------------------------------
# Les couches « app » de chaque environnement lisent l'adresse du dépôt ici, sans dépendre de cet état.
locals {
  ci_contract = {
    "plan-role-arn"         = module.github_oidc.plan_role_arn
    "deploy-role-arn"       = module.github_oidc.deploy_role_arn
    "workload-boundary-arn" = module.github_oidc.workload_boundary_arn
  }
}

module "ci_contract" {
  source = "../modules/contract-publish"

  project     = var.project
  scope       = "shared"
  component   = "ci"
  description = "Contrat de la couche shared"
  values      = local.ci_contract
}

module "agent_registry_contract" {
  source = "../modules/contract-publish"

  project     = var.project
  scope       = "shared"
  component   = "agent-registry"
  description = "Contrat de la couche shared"
  values = {
    "repository-name" = module.agent_registry.repository_name
    "repository-url"  = module.agent_registry.repository_url
    "repository-arn"  = module.agent_registry.repository_arn
  }
}
