# Module de couche « gateway » (P8.2, ADR-0074) : la Gateway AgentCore (MCP) devant la Lambda d'outils, configurée
# à partir des CONTRATS des couches « tools » et « shared » (ADR-0027), et son propre contrat pour le Runtime (P8.5).
# Appelé par infra/envs/<env>/gateway, qui ne fournit que des valeurs.

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  # Le rôle du Runtime (P8.5) n'existe pas encore : son nom est réservé ici, et la Gateway l'accepte d'avance.
  runtime_role_arn = "arn:aws:iam::${local.account_id}:role/${var.project}-${var.environment}-runtime"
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

  name                 = "${var.project}-${var.environment}-gateway-tester"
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
    "tester-role-arn" = try(aws_iam_role.tester[0].arn, "-")
  }
}
