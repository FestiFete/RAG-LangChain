# Module de couche « edge » (ADR-0063) : la façade publique (module frontend) devant la Lambda de la couche
# « app », dont elle lit le CONTRAT (ADR-0027). Elle publie son propre contrat pour la couche observability.
# Appelé par infra/envs/<env>/edge, qui ne fournit que des valeurs et les deux fournisseurs (région, us-east-1).

data "aws_caller_identity" "current" {}

locals {
  prefix = "${var.project}-${var.environment}"
}

# La fonction derrière /api/* : l'ancienne Lambda d'agent (« api ») ou le BFF (« bff ») ; même forme de contrat.
module "api" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "bff" # la fonction derrière /api/* (ADR-0083 ; l'ancienne Lambda « api » est retirée, ADR-0089)
  keys      = ["function-name", "function-url"]
}

locals {
  api = module.api.values
}

module "waf" {
  source    = "../../modules/web-acl"
  providers = { aws = aws.us_east_1 }

  name       = "${local.prefix}-web"
  rate_limit = var.rate_limit
}

module "frontend" {
  source = "../../modules/frontend"

  name               = "${local.prefix}-web"
  bucket_name        = "${local.prefix}-web-${data.aws_caller_identity.current.account_id}"
  site_dir           = "${path.root}/../../../../web" # racines à infra/envs/<env>/edge : même chemin partout
  api_function_name  = local.api["function-name"]
  api_function_url   = local.api["function-url"]
  api_function_alias = var.api_function_alias
  web_acl_arn        = module.waf.arn
  price_class        = "PriceClass_All" # exigé par le forfait (« Global CDN ») ; sans surcoût sous forfait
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
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "edge"
  description = "Contrat de la couche edge (${var.environment})"
  values = {
    "distribution-id"     = module.frontend.distribution_id
    "distribution-arn"    = module.frontend.distribution_arn
    "distribution-domain" = module.frontend.distribution_domain
    "bucket-name"         = module.frontend.bucket_name
    "web-acl-name"        = module.waf.name
  }
}
