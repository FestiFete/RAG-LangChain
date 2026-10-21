# Couche « app » de l'environnement (prod) : la Lambda de l'agent.
# Toute la logique est dans le module de couche infra/layers/app (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/app"

  project              = var.project
  environment          = var.environment
  region               = var.region
  image_tag            = var.image_tag
  reserved_concurrency = var.reserved_concurrency
}
