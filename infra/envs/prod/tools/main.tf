# Couche « tools » de l'environnement (prod) : la Lambda des outils de l'agent (P8.1, ADR-0072).
# Toute la logique est dans le module de couche infra/layers/tools (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/tools"

  project              = var.project
  environment          = var.environment
  region               = var.region
  reserved_concurrency = var.reserved_concurrency
}
