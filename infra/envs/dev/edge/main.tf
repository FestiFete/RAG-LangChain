# Couche « edge » de l'environnement : la façade publique (module frontend) devant la Lambda de la couche
# « app », dont elle lit le CONTRAT (ADR-0027). Elle publie son propre contrat pour la couche observability.

data "aws_caller_identity" "current" {}

locals {
  prefix = "${var.project}-${var.environment}"
}

data "aws_ssm_parameter" "api" {
  for_each = toset(["function-name", "function-url"])
  name     = "/${var.project}/${var.environment}/api/${each.key}"
}

locals {
  api = { for k, p in data.aws_ssm_parameter.api : k => nonsensitive(p.value) } # contrat non secret
}

module "frontend" {
  source = "../../../modules/frontend"

  name              = "${local.prefix}-web"
  bucket_name       = "${local.prefix}-web-${data.aws_caller_identity.current.account_id}"
  site_dir          = "${path.root}/../../../../web"
  api_function_name = local.api["function-name"]
  api_function_url  = local.api["function-url"]
  web_acl_arn       = null # P4.3
}

# --- Contrat publié pour la couche observability (P5) et la CI (P6) -----------------------------------
locals {
  contract = {
    "distribution-id"     = module.frontend.distribution_id
    "distribution-arn"    = module.frontend.distribution_arn
    "distribution-domain" = module.frontend.distribution_domain
    "bucket-name"         = module.frontend.bucket_name
  }
}

resource "aws_ssm_parameter" "contract" {
  for_each = local.contract

  name        = "/${var.project}/${var.environment}/edge/${each.key}"
  description = "Contrat de la couche edge (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
