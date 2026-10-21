# Couche « observability » de l'environnement : métriques, alarmes, notifications et tableau de bord (module
# observability), à partir des CONTRATS des couches app et edge (ADR-0027).

data "aws_ssm_parameter" "api" {
  for_each = toset(["function-name", "log-group", "role-name"])
  name     = "/${var.project}/${var.environment}/api/${each.key}"
}

data "aws_ssm_parameter" "edge" {
  for_each = toset(["distribution-id", "web-acl-name"])
  name     = "/${var.project}/${var.environment}/edge/${each.key}"
}

# Créé une fois hors de Terraform (aws ssm put-parameter) : l'adresse n'apparaît pas dans le dépôt public.
data "aws_ssm_parameter" "alert_email" {
  name = "/${var.project}/shared/alert-email"
}

locals {
  api  = { for k, p in data.aws_ssm_parameter.api : k => nonsensitive(p.value) }
  edge = { for k, p in data.aws_ssm_parameter.edge : k => nonsensitive(p.value) }
}

module "observability" {
  source = "../../../modules/observability"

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
resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = {
    "alerts-topic-arn" = module.observability.alerts_topic_arn
    "dashboard-name"   = module.observability.dashboard_name
  }

  name        = "/${var.project}/${var.environment}/observability/${each.key}"
  description = "Contrat de la couche observability (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
