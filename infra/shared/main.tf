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

# --- Contrat inter-couches (ADR-0027) ---------------------------------------------------------------
# Les couches « app » de chaque environnement lisent l'adresse du dépôt ici, sans dépendre de cet état.
locals {
  contract = {
    "repository-name" = module.registry.repository_name
    "repository-url"  = module.registry.repository_url
    "repository-arn"  = module.registry.repository_arn
  }
}

resource "aws_ssm_parameter" "contract" {
  for_each = local.contract

  name        = "/${var.project}/shared/container-registry/${each.key}"
  description = "Contrat de la couche shared : ${each.key}"
  type        = "String"
  value       = each.value
}
