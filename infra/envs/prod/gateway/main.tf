# Couche « gateway » de l'environnement (prod) : la Gateway AgentCore (MCP) devant la Lambda d'outils (P8.2, ADR-0074).
# Toute la logique est dans le module de couche infra/layers/gateway (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement) et les fournisseurs.

module "layer" {
  source = "../../../layers/gateway"

  project     = var.project
  environment = var.environment

  tester_permission_set = var.tester_permission_set
  policy_engine_mode    = var.policy_engine_mode
}
