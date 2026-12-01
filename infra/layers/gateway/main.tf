# Module de couche « gateway » (P8.2, ADR-0074) : la Gateway AgentCore (MCP) devant la Lambda d'outils, configurée
# à partir des CONTRATS des couches « tools » et « shared » (ADR-0027), et son propre contrat pour le Runtime (P8.5).
# Appelé par infra/envs/<env>/gateway, qui ne fournit que des valeurs.

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  # Le rôle du Runtime (P8.5) n'existe pas encore : son nom est réservé ici, et la Gateway l'accepte d'avance.
  runtime_role_name = "${var.project}-${var.environment}-runtime"
  tester_role_name  = "${var.project}-${var.environment}-gateway-tester"
  runtime_role_arn  = "arn:aws:iam::${local.account_id}:role/${local.runtime_role_name}"
}

module "tools" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "tools"
  keys      = ["function-name", "function-arn"]
}

module "ci" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "ci"
  keys      = ["workload-boundary-arn"]
}

module "gateway" {
  source = "../../modules/agentcore-gateway"

  name         = "${var.project}-${var.environment}-gateway"
  description  = "Outils MCP de l'agent constitutionnel (${var.environment})"
  instructions = "Outils de lecture de la Constitution française de 1958 : get_article pour un article cité par son numéro, search_constitution pour une question sur un thème."
  target_name  = "constitution"

  tools_function_name = module.tools.values["function-name"]
  tools_function_arn  = module.tools.values["function-arn"]
  # La MÊME description que celle testée avec la Lambda (tests/test_tools.py) : une seule source.
  tool_schemas = jsondecode(file("${path.module}/../../../src/rag_tools/tool_schemas.json"))

  permissions_boundary_arn = module.ci.values["workload-boundary-arn"]
  policy_engine_mode       = var.policy_engine_mode
  # Entrée (P8.3, ADR-0075) : le Runtime, et en dev le rôle testeur. Personne d'autre, administrateur compris.
  allowed_invoker_arns = concat([local.runtime_role_arn], aws_iam_role.tester[*].arn)
}

# --- Rôle testeur (dev seulement, P8.3) -------------------------------------------------------------------
# Pour appeler la Gateway à la main avant que le Runtime existe : l'administrateur, refusé en direct, endosse ce
# rôle (scripts/call_gateway.py --as tester). Il ne peut QU'appeler cette Gateway, et seulement une heure.
data "aws_iam_policy_document" "tester_assume" {
  count = var.tester_permission_set == null ? 0 : 1

  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${local.account_id}:root"] # le compte délègue…
    }

    condition { # … mais seulement aux sessions de CE jeu de permissions IAM Identity Center
      test     = "ArnLike"
      variable = "aws:PrincipalArn"
      values   = ["arn:aws:iam::${local.account_id}:role/aws-reserved/sso.amazonaws.com/*/AWSReservedSSO_${var.tester_permission_set}_*"]
    }
  }
}

resource "aws_iam_role" "tester" {
  count = var.tester_permission_set == null ? 0 : 1

  name                 = local.tester_role_name
  description          = "Tests manuels de la Gateway ${var.project}-${var.environment}-gateway (dev) : InvokeGateway, rien d'autre"
  assume_role_policy   = data.aws_iam_policy_document.tester_assume[0].json
  permissions_boundary = module.ci.values["workload-boundary-arn"]
  max_session_duration = 3600
}

data "aws_iam_policy_document" "tester" {
  statement {
    sid       = "InvokeThisGateway"
    actions   = ["bedrock-agentcore:InvokeGateway"]
    resources = [module.gateway.gateway_arn]
  }
}

resource "aws_iam_role_policy" "tester" {
  count = var.tester_permission_set == null ? 0 : 1

  name   = "invoke-gateway"
  role   = aws_iam_role.tester[0].id
  policy = data.aws_iam_policy_document.tester.json
}

# --- Politiques Cedar des appels d'outils (P8.4, ADR-0076) ---------------------------------------------------
# Une politique par outil, dans policies/*.cedar.tftpl : du Cedar lisible, complété ici. Cedar voit l'appelant
# SigV4 comme AgentCore::IamEntity, dont l'id est l'ARN STS du rôle endossé, sans nom de session.
locals {
  callers = concat(
    ["arn:aws:sts::${local.account_id}:assumed-role/${local.runtime_role_name}"],
    [for r in aws_iam_role.tester : "arn:aws:sts::${local.account_id}:assumed-role/${r.name}"],
  )
  policy_variables = {
    target      = module.gateway.target_name
    gateway_arn = module.gateway.gateway_arn
    callers     = local.callers
    articles    = jsondecode(file("${path.module}/policies/articles.json")) # scripts/list_articles.py
  }
}

resource "aws_bedrockagentcore_policy" "tools" {
  for_each = toset(["get_article", "search_constitution"])

  # Le nom d'une politique est unique dans le COMPTE, pas seulement dans son moteur (constaté au premier déploiement
  # de la prod, D1 : ConflictException sur un moteur vide) : il porte donc l'environnement.
  name             = "${each.key}_${var.environment}"
  policy_engine_id = module.gateway.policy_engine_id
  description      = "Appels autorisés de l'outil ${each.key} (${var.environment})"

  # FAIL_ON_ANY_FINDINGS (défaut) : la politique est refusée si l'analyse automatique la trouve invalide,
  # trop large (autorise tout) ou sans effet.
  definition {
    cedar {
      statement = templatefile("${path.module}/policies/${each.key}.cedar.tftpl", local.policy_variables)
    }
  }

  # La politique est vérifiée contre le schéma des outils, que la Gateway tire de sa cible : la cible d'abord.
  depends_on = [module.gateway]

  # Changer de nom remplace la politique : la nouvelle d'abord, pour que l'outil ne soit jamais sans autorisation
  # (Cedar refuse tout ce qu'aucune politique ne permet).
  lifecycle {
    create_before_destroy = true
  }
}

# --- Contrat publié pour le Runtime (P8.5) et les scripts -------------------------------------------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "gateway"
  description = "Contrat de la couche gateway (${var.environment})"
  values = {
    "gateway-id"  = module.gateway.gateway_id
    "gateway-arn" = module.gateway.gateway_arn
    "gateway-url" = module.gateway.gateway_url
    "role-name"   = module.gateway.role_name
    # « - » : pas de testeur (prod). Un paramètre SSM ne peut pas être vide.
    "tester-role-arn"  = try(aws_iam_role.tester[0].arn, "-")
    "policy-engine-id" = module.gateway.policy_engine_id
  }
}
