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

module "waf" {
  source    = "../../../modules/web-acl"
  providers = { aws = aws.us_east_1 }

  name       = "${local.prefix}-web"
  rate_limit = var.rate_limit
}

module "frontend" {
  source = "../../../modules/frontend"

  name              = "${local.prefix}-web"
  bucket_name       = "${local.prefix}-web-${data.aws_caller_identity.current.account_id}"
  site_dir          = "${path.root}/../../../../web"
  api_function_name = local.api["function-name"]
  api_function_url  = local.api["function-url"]
  web_acl_arn       = module.waf.arn
  price_class       = "PriceClass_All" # exigé par le forfait (« Global CDN ») ; sans surcoût sous forfait
}

# --- Forfait CloudFront à prix fixe : CDN + WAF à 0 €/mois, sans dépassement facturé (ADR-0051) ----------
# Tant que l'abonnement existe, le WAF ne peut pas être retiré de la distribution, ni la distribution supprimée.
resource "aws_pricingplanmanager_subscription" "cloudfront" {
  count    = var.pricing_plan_tier == null ? 0 : 1
  provider = aws.us_east_1

  plan_family   = "CloudFront"
  plan_tier     = var.pricing_plan_tier
  resource_arns = [module.frontend.distribution_arn, module.waf.arn]
}

# --- Contrat publié pour la couche observability (P5) et la CI (P6) -----------------------------------
locals {
  contract = {
    "distribution-id"     = module.frontend.distribution_id
    "distribution-arn"    = module.frontend.distribution_arn
    "distribution-domain" = module.frontend.distribution_domain
    "bucket-name"         = module.frontend.bucket_name
    "web-acl-name"        = module.waf.name
  }
}

resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = local.contract

  name        = "/${var.project}/${var.environment}/edge/${each.key}"
  description = "Contrat de la couche edge (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
