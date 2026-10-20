# Couche « shared » : le registre d'images, commun à dev et prod (ADR-0044).
# Le compte n'est écrit nulle part : il est lu à l'exécution (ADR-0028, compte paramétré).

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
}

module "registry" {
  source = "../modules/container-registry"

  repository_name = "${var.project}-api"
  max_image_count = var.max_image_count
  # Toutes les fonctions du projet (rag-dev-api, rag-prod-api…), et elles seules.
  lambda_source_arn_patterns = ["arn:aws:lambda:${var.region}:${local.account_id}:function:${var.project}-*"]
}

# --- CI/CD : GitHub Actions par OIDC, sans clé stockée (ADR-0029, ADR-0056) ----------------------------------
module "github_oidc" {
  source = "../modules/github-oidc"

  github_repository         = var.github_repository
  github_repository_ids     = var.github_repository_ids
  deploy_environments       = ["dev"]
  protected_parameter_paths = ["/${var.project}/*/langfuse/*"]
}

# --- Contrat inter-couches (ADR-0027) ---------------------------------------------------------------
# Les couches « app » de chaque environnement lisent l'adresse du dépôt ici, sans dépendre de cet état.
locals {
  contract = {
    "repository-name" = module.registry.repository_name
    "repository-url"  = module.registry.repository_url
    "repository-arn"  = module.registry.repository_arn
  }
  ci_contract = {
    "plan-role-arn"   = module.github_oidc.plan_role_arn
    "deploy-role-arn" = module.github_oidc.deploy_role_arn
  }
}

resource "aws_ssm_parameter" "ci_contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = local.ci_contract

  name        = "/${var.project}/shared/ci/${each.key}"
  description = "Contrat de la couche shared : ${each.key}"
  type        = "String"
  value       = each.value
}

resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = local.contract

  name        = "/${var.project}/shared/container-registry/${each.key}"
  description = "Contrat de la couche shared : ${each.key}"
  type        = "String"
  value       = each.value
}
