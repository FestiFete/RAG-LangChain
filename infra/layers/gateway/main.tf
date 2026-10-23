# Module de couche « gateway » (P8.2, ADR-0074) : la Gateway AgentCore (MCP) devant la Lambda d'outils, configurée
# à partir des CONTRATS des couches « tools » et « shared » (ADR-0027), et son propre contrat pour le Runtime (P8.5).
# Appelé par infra/envs/<env>/gateway, qui ne fournit que des valeurs.

module "tools" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = var.environment
  component = "tools"
  keys      = ["function-name", "function-arn"]
}

module "ci" {
  source = "../../modules/contract-read"

  project   = var.project
  scope     = "shared"
  component = "ci"
  keys      = ["workload-boundary-arn"]
}

module "gateway" {
  source = "../../modules/agentcore-gateway"

  name         = "${var.project}-${var.environment}-gateway"
  description  = "Outils MCP de l'agent constitutionnel (${var.environment})"
  instructions = "Outils de lecture de la Constitution française de 1958 : get_article pour un article cité par son numéro, search_constitution pour une question sur un thème."
  target_name  = "constitution"

  tools_function_name = module.tools.values["function-name"]
  tools_function_arn  = module.tools.values["function-arn"]
  # La MÊME description que celle testée avec la Lambda (tests/test_tools.py) : une seule source.
  tool_schemas = jsondecode(file("${path.module}/../../../src/rag_tools/tool_schemas.json"))

  permissions_boundary_arn = module.ci.values["workload-boundary-arn"]
}

# --- Contrat publié pour le Runtime (P8.5) et les scripts -------------------------------------------------
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "gateway"
  description = "Contrat de la couche gateway (${var.environment})"
  values = {
    "gateway-id"  = module.gateway.gateway_id
    "gateway-arn" = module.gateway.gateway_arn
    "gateway-url" = module.gateway.gateway_url
    "role-name"   = module.gateway.role_name
  }
}
