# L'agent sur AgentCore Runtime (P8.5c, ADR-0080) : une microVM par session, qui exécute notre image ARM64.
#
#   BFF (SigV4) ─────► endpoint « live » ──► version N du Runtime ──► conteneur (rôle d'exécution)
#                                                                         ├─► Bedrock (profils « eu. »)
#                                                                         └─► Gateway (InvokeGateway, SigV4)
#
# Chaque modification du Runtime crée une VERSION immuable. L'endpoint DEFAULT (créé par AgentCore) suit toujours
# la dernière ; l'endpoint « live » désigne une version précise : on revient en arrière en le repointant, comme
# l'alias « live » de la Lambda (ADR-0065).

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
  # Le Runtime nomme ses groupes de journaux « <identifiant>-<endpoint> », l'identifiant étant « <nom>-<suffixe> ».
  log_groups = "arn:aws:logs:${local.region}:${local.account_id}:log-group:/aws/bedrock-agentcore/runtimes/${var.name}-*"
}

# --- Rôle d'exécution ------------------------------------------------------------------------------------------
data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock-agentcore.amazonaws.com"]
    }

    # Confused deputy : seul un Runtime de CE compte, et de CE nom, peut endosser le rôle.
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:bedrock-agentcore:${local.region}:${local.account_id}:runtime/${var.name}-*"]
    }
  }
}

resource "aws_iam_role" "this" {
  name                 = var.role_name
  description          = "Rôle d'exécution du Runtime ${var.name} : son image, ses journaux, Bedrock (profils eu.) et la Gateway"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  permissions_boundary = var.permissions_boundary_arn # même plafond que les autres rôles du projet (ADR-0060)
}

data "aws_iam_policy_document" "permissions" {
  # L'image : seulement CE dépôt. Le jeton ECR n'a pas de ressource (« * » imposé par AWS).
  statement {
    sid       = "PullOwnImage"
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = [var.repository_arn]
  }
  statement {
    sid       = "GetRegistryToken"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  # Les journaux (sortie standard du conteneur) : le Runtime crée lui-même ses groupes, puis y écrit.
  statement {
    sid       = "CreateOwnLogGroups"
    actions   = ["logs:CreateLogGroup", "logs:DescribeLogStreams"]
    resources = [local.log_groups]
  }
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${local.log_groups}:log-stream:*"]
  }

  # Les traces vont dans le flux « spans » du groupe de l'agent (P8.8, ADR-0085) : à chaque mise à jour, AgentCore
  # pose, avec CE rôle, la politique de ressource du groupe qui autorise X-Ray à y écrire. Sans ce droit : refus
  # (constaté dans CloudTrail), et toutes les traces sont perdues, sans erreur visible dans le conteneur.
  statement {
    sid       = "AllowTracesIntoOwnLogGroups"
    actions   = ["logs:PutResourcePolicy"]
    resources = [local.log_groups]
  }

  # Les traces de l'agent (P8.8, ADR-0085) : ADOT les envoie à X-Ray (OTLP), qui les range dans aws/spans
  # (Transaction Search). Ces actions n'ont pas de ressource (« * » imposé par AWS).
  statement {
    sid = "WriteTraces"
    actions = [
      "xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules", "xray:GetSamplingTargets",
    ]
    resources = ["*"]
  }

  # Converse passe par un profil d'inférence (eu.…), qui route vers le modèle dans une région d'Europe :
  # le droit sur le modèle n'existe QUE par l'un de nos profils (même règle que la Lambda, ADR-0030).
  statement {
    sid       = "InvokeViaInferenceProfiles"
    actions   = ["bedrock:InvokeModel"]
    resources = var.bedrock_inference_profile_arns
  }
  statement {
    sid       = "InvokeFoundationModelsOnlyThroughProfiles"
    actions   = ["bedrock:InvokeModel"]
    resources = var.bedrock_foundation_model_arns

    condition {
      test     = "StringLike"
      variable = "bedrock:InferenceProfileArn"
      values   = var.bedrock_inference_profile_arns
    }
  }

  # Les outils : CETTE Gateway, qui accepte d'avance le rôle (politique de ressource, ADR-0075 ; Cedar, ADR-0076).
  statement {
    sid       = "InvokeToolsGateway"
    actions   = ["bedrock-agentcore:InvokeGateway"]
    resources = [var.gateway_arn]
  }

  # La mémoire de la conversation (P8.7, ADR-0084) : écrire un échange, relire une session, l'effacer. Rien d'autre
  # (ni mémoire longue, ni lecture d'autres mémoires).
  dynamic "statement" {
    for_each = var.memory_arn == null ? [] : [var.memory_arn]
    content {
      sid       = "UseConversationMemory"
      actions   = ["bedrock-agentcore:CreateEvent", "bedrock-agentcore:ListEvents", "bedrock-agentcore:DeleteEvent"]
      resources = [statement.value]
    }
  }
}

resource "aws_iam_role_policy" "this" {
  name   = "runtime"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.permissions.json
}

# IAM est à cohérence différée (constaté deux fois, ADR-0074 et ADR-0076) : AgentCore vérifie le rôle à la création.
resource "time_sleep" "role_propagation" {
  create_duration = "20s"

  triggers = {
    role_arn = aws_iam_role.this.arn
    policy   = aws_iam_role_policy.this.policy
  }
}

# --- Runtime ---------------------------------------------------------------------------------------------------
resource "aws_bedrockagentcore_agent_runtime" "this" {
  agent_runtime_name = var.name
  description        = var.description
  role_arn           = aws_iam_role.this.arn

  agent_runtime_artifact {
    container_configuration {
      container_uri = var.image_uri # par EMPREINTE : la version du Runtime désigne des octets précis
    }
  }

  # PUBLIC : le conteneur sort sur Internet (Bedrock, Gateway) sans VPC ni NAT (~32 $/mois écartés, ADR-0070).
  network_configuration {
    network_mode = "PUBLIC"
  }

  protocol_configuration {
    server_protocol = "HTTP" # /ping et /invocations (ADR-0079)
  }

  # Une session inactive est arrêtée vite : la microVM est facturée tant qu'elle vit, et démarre en ~1 s.
  lifecycle_configuration {
    idle_runtime_session_timeout = var.idle_session_timeout_s
    max_lifetime                 = var.max_lifetime_s
  }

  environment_variables = var.environment_variables

  depends_on = [time_sleep.role_propagation]
}

# --- Endpoint « live » -----------------------------------------------------------------------------------------
# Par défaut, la dernière version ; endpoint_version fixe une version précise (retour arrière).
resource "aws_bedrockagentcore_agent_runtime_endpoint" "live" {
  name                  = var.endpoint_name
  agent_runtime_id      = aws_bedrockagentcore_agent_runtime.this.agent_runtime_id
  agent_runtime_version = coalesce(var.endpoint_version, aws_bedrockagentcore_agent_runtime.this.agent_runtime_version)
  description           = "Version servie au public (retour arrière : endpoint_version)"
}

# --- Politique de ressource : qui peut appeler (P8.6b, ADR-0082) ----------------------------------------------
# Comme pour la Gateway (ADR-0075) : un Deny explicite pour tout aws:PrincipalArn hors de la liste, administrateur
# compris. Une condition, et non un principal nommé : le rôle du BFF peut ne pas exister encore.
data "aws_iam_policy_document" "resource" {
  statement {
    sid       = "OnlyAllowedInvokers"
    effect    = "Deny"
    actions   = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = [aws_bedrockagentcore_agent_runtime.this.agent_runtime_arn]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "ArnNotEquals" # refusé si l'ARN n'est AUCUN de ceux de la liste
      variable = "aws:PrincipalArn"
      values   = var.allowed_invoker_arns
    }
  }
}

resource "aws_bedrockagentcore_resource_policy" "this" {
  resource_arn = aws_bedrockagentcore_agent_runtime.this.agent_runtime_arn
  policy       = data.aws_iam_policy_document.resource.json
}

# --- Conservation des journaux (P8.8, ADR-0085) ------------------------------------------------------------------
# AgentCore crée lui-même un groupe par endpoint (« <identifiant>-DEFAULT », « <identifiant>-live »), une seconde
# après le Runtime et l'endpoint (constaté) : Terraform ne peut ni le créer avant (l'identifiant n'est connu
# qu'après), ni l'adopter. Sans rien faire, AWS garde tout indéfiniment. On fixe donc la conservation juste après,
# par l'API, en réessayant le temps que le groupe apparaisse. Commande idempotente : la rejouer ne change rien.
resource "terraform_data" "log_retention" {
  for_each = toset(["DEFAULT", var.endpoint_name])

  triggers_replace = [aws_bedrockagentcore_agent_runtime.this.agent_runtime_id, var.log_retention_days]

  provisioner "local-exec" {
    command = <<-EOT
      for attempt in 1 2 3 4 5 6; do
        aws logs put-retention-policy --region ${local.region} --retention-in-days ${var.log_retention_days} \
          --log-group-name "/aws/bedrock-agentcore/runtimes/${aws_bedrockagentcore_agent_runtime.this.agent_runtime_id}-${each.key}" && exit 0
        sleep 10
      done
      exit 1
    EOT
  }

  depends_on = [aws_bedrockagentcore_agent_runtime_endpoint.live]
}
