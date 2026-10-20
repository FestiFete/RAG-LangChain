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

# --- Budget et coupe-circuit budgétaire (ADR-0054) --------------------------------------------------------
# Le budget porte sur TOUT le compte (dédié au projet) ; avec un environnement prod (P7), il passera dans une
# couche de compte et protégera les rôles des deux environnements.
module "budget_guard" {
  source = "../../../modules/budget-guard"

  name                 = "${var.project}-${var.environment}"
  monthly_limit_usd    = var.monthly_budget_usd
  protected_role_names = [local.api["role-name"]]
  alerts_topic_arn     = module.observability.alerts_topic_arn
}

# --- Contrat publié (CI P6) ----------------------------------------------------------------
resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = {
    "alerts-topic-arn" = module.observability.alerts_topic_arn
    "dashboard-name"   = module.observability.dashboard_name
    "budget-name"      = module.budget_guard.budget_name
    "budget-action-id" = module.budget_guard.action_id
  }

  name        = "/${var.project}/${var.environment}/observability/${each.key}"
  description = "Contrat de la couche observability (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
