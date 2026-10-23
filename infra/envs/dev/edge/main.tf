# Couche « edge » de l'environnement : la façade publique (CloudFront, WAF, page).
# Toute la logique est dans le module de couche infra/layers/edge (ADR-0063) ; cette racine ne porte que
# l'identité (backend, environnement), les fournisseurs et les valeurs propres à l'environnement.

module "layer" {
  source = "../../../layers/edge"

  providers = {
    aws           = aws
    aws.us_east_1 = aws.us_east_1
  }

  project     = var.project
  environment = var.environment

  api_component = var.api_component
}
