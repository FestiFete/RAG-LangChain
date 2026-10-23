# Couche « bff » de l'environnement : la Lambda mince entre CloudFront et l'agent sur AgentCore Runtime
# (P8.6b, ADR-0082). Toute la logique est dans le module de couche infra/layers/bff (ADR-0063) ; cette racine ne
# porte que l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/bff"

  project              = var.project
  environment          = var.environment
  reserved_concurrency = var.reserved_concurrency
}
