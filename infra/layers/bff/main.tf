# Module de couche « bff » (P8.6b, ADR-0082) : la Lambda mince entre CloudFront et l'agent, configurée à partir des
# CONTRATS des couches « agent » (Runtime) et « shared » (limite), et son propre contrat, de MÊME FORME que celui de
# l'ancienne Lambda d'agent (« api ») : la couche edge peut basculer de l'un à l'autre (P8.6c).
# Appelé par infra/envs/<env>/bff, qui ne fournit que des valeurs.

module "agent" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "agent"
  keys      = ["runtime-arn", "endpoint-name"]
}

module "ci" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "ci"
  keys      = ["workload-boundary-arn"]
}

# --- Filtre d'attaques de prompt sur la question (C2, ADR-0096) -------------------------------------------------
# Un guardrail par niveau demandé : en dev, les deux, pour les comparer sur le jeu adversarial (mesure CLASSIC
# contre STANDARD) ; le BFF n'en appelle qu'un, celui de guardrail_tier. Un guardrail inutilisé ne coûte rien.
module "guardrail" {
  source   = "../../modules/prompt-guardrail"
  for_each = toset(var.guardrail_tiers)

  name     = "${var.project}-${var.environment}-prompt-attack-${lower(each.key)}"
  tier     = each.key
  mode     = var.guardrail_mode
  strength = var.guardrail_strength
}

locals {
  screening = var.guardrail_tier == null ? null : module.guardrail[var.guardrail_tier]
}

module "bff" {
  source = "../../modules/bff"

  # Le nom du rôle est celui que le Runtime accepte d'avance (layers/agent : allowed_invoker_arns).
  function_name        = "${var.project}-${var.environment}-bff"
  source_dir           = "${path.module}/../../../src/rag_bff"
  runtime_arn          = module.agent.values["runtime-arn"]
  runtime_qualifier    = module.agent.values["endpoint-name"]
  reserved_concurrency = var.reserved_concurrency

  permissions_boundary_arn = module.ci.values["workload-boundary-arn"]

  guardrail = local.screening == null ? null : {
    id            = local.screening.id
    version       = local.screening.version
    mode          = local.screening.mode
    resource_arns = local.screening.apply_resource_arns
  }
}

# --- Contrat publié pour la couche edge (P8.6c) : les mêmes clés que l'ancienne Lambda (« api ») -------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "bff"
  description = "Contrat de la couche bff (${var.environment})"
  values = {
    "function-name" = module.bff.function_name
    "function-arn"  = module.bff.function_arn
    "function-url"  = module.bff.function_url
    "role-name"     = module.bff.role_name
    "log-group"     = module.bff.log_group_name
  }
}
