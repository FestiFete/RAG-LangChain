# Module de couche « observability » (ADR-0063) : métriques, alarmes, notifications et tableau de bord (module
# observability), à partir des CONTRATS des couches bff, agent et edge (ADR-0027).
# Appelé par infra/envs/<env>/observability, qui ne fournit que des valeurs.

# La fonction surveillée : celle qui sert /api/* (même valeur que la couche edge, P8.6c). Le BFF journalise les mêmes
# événements que l'ancienne Lambda ; les mesures propres à l'agent (refus, tokens) viennent du Runtime (P8.8).
module "api" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "bff" # la fonction derrière /api/* (ADR-0083 ; l'ancienne Lambda « api » est retirée, ADR-0089)
  keys      = ["function-name", "log-group", "role-name"]
}

# Derrière le BFF, l'agent tourne dans AgentCore Runtime : ses journaux sont ailleurs (P8.8, ADR-0085).
module "agent" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "agent"
  keys      = ["log-group", "runtime-arn", "runtime-id", "endpoint-name", "memory-id"]
}

# La Gateway et son moteur Cedar : leurs métriques alimentent les alarmes AgentCore (C1c, ADR-0095).
module "gateway" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "gateway"
  keys      = ["gateway-arn", "policy-engine-id"]
}

module "edge" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "edge"
  keys      = ["distribution-id", "web-acl-name"]
}

data "aws_caller_identity" "current" {}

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
  agent_log_group_name     = module.agent.values["log-group"]
  distribution_id          = local.edge["distribution-id"]
  web_acl_name             = local.edge["web-acl-name"]
  daily_cost_threshold_usd = var.daily_cost_threshold_usd

  agentcore = {
    runtime_arn = module.agent.values["runtime-arn"]
    # « rag_dev_agent-54r0ap7m2A » → « rag_dev_agent::live » : le nom du Runtime, sans son suffixe, et l'endpoint
    runtime_metric_name = "${regex("^(.*)-[^-]+$", module.agent.values["runtime-id"])[0]}::${module.agent.values["endpoint-name"]}"
    gateway_arn         = module.gateway.values["gateway-arn"]
    memory_arn          = "arn:aws:bedrock-agentcore:${var.region}:${data.aws_caller_identity.current.account_id}:memory/${module.agent.values["memory-id"]}"
    policy_engine_id    = module.gateway.values["policy-engine-id"]
  }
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
