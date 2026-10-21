# Couche « data » de l'environnement (prod) : la base vectorielle.
# Toute la logique est dans le module de couche infra/layers/data (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/data"

  project     = var.project
  environment = var.environment
}
