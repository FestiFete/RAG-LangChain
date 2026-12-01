# Couche « agent » de l'environnement (prod) : l'agent LangGraph sur AgentCore Runtime (P8.5c, ADR-0080).
# Toute la logique est dans le module de couche infra/layers/agent (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement) et les fournisseurs.

module "layer" {
  source = "../../../layers/agent"

  project     = var.project
  environment = var.environment
  region      = var.region
  image_tag   = var.image_tag

  endpoint_version = var.endpoint_version
  trace_content    = var.trace_content

  candidate_invoker_role_names = var.candidate_invoker_role_names
}
