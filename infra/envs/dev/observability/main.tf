# Couche « observability » de l'environnement : alarmes, notifications et tableau de bord.
# Toute la logique est dans le module de couche infra/layers/observability (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/observability"

  project     = var.project
  environment = var.environment

  api_component = var.api_component
  region        = var.region
}
