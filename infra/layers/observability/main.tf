# Module de couche « observability » (ADR-0063) : métriques, alarmes, notifications et tableau de bord (module
# observability), à partir des CONTRATS des couches app et edge (ADR-0027).
# Appelé par infra/envs/<env>/observability, qui ne fournit que des valeurs.

module "api" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "api"
  keys      = ["function-name", "log-group", "role-name"]
}

module "edge" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "edge"
  keys      = ["distribution-id", "web-acl-name"]
}

# Créé une fois hors de Terraform (aws ssm put-parameter) : l'adresse n'apparaît pas dans le dépôt public.
data "aws_ssm_parameter" "alert_email" {
  name = "/${var.project}/shared/alert-email"
}

locals {
  api  = module.api.values
  edge = module.edge.values
}

module "observability" {
  source = "../../modules/observability"

  name                     = "${var.project}-${var.environment}"
  region                   = var.region
  alert_email              = data.aws_ssm_parameter.alert_email.value # reste sensible : masqué dans le plan
  function_name            = local.api["function-name"]
  log_group_name           = local.api["log-group"]
  distribution_id          = local.edge["distribution-id"]
  web_acl_name             = local.edge["web-acl-name"]
  daily_cost_threshold_usd = var.daily_cost_threshold_usd
}

# Le budget et le coupe-circuit portent sur TOUT le compte : ils sont dans la couche infra/account (ADR-0061),
# qui protège la Lambda de chaque environnement.

# --- Contrat publié (CI P6) ----------------------------------------------------------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "observability"
  description = "Contrat de la couche observability (${var.environment})"
  values = {
    "alerts-topic-arn" = module.observability.alerts_topic_arn
    "dashboard-name"   = module.observability.dashboard_name
  }
}
