# Module de couche « data » (ADR-0063) : la base vectorielle de l'environnement et son CONTRAT (ADR-0027).
# Appelé par infra/envs/<env>/data, qui ne fournit que des valeurs.

locals {
  prefix = "${var.project}-${var.environment}"
}

module "vector_store" {
  source = "../../modules/vector-store"

  bucket_name     = "${local.prefix}-vectors"
  index_name      = "constitution-articles"
  dimension       = var.embedding_dimension
  distance_metric = "cosine"
  # Filtrables : article, texte, page (utilisés par get_article). Le reste sert à l'affichage.
  non_filterable_metadata_keys = ["_page_content", "titre", "pages", "alineas", "source"]
}

# La couche « app » lit ces paramètres au lieu de dépendre de l'état Terraform de cette couche.
module "contract" {
  source = "../../modules/contract-publish"

  project     = var.project
  scope       = var.environment
  component   = "vector-store"
  description = "Contrat de la couche data (${var.environment})"
  values = {
    "bucket-name"     = module.vector_store.bucket_name
    "index-name"      = module.vector_store.index_name
    "index-arn"       = module.vector_store.index_arn
    "dimension"       = tostring(module.vector_store.dimension)
    "embedding-model" = var.embedding_model # l'index n'est valable que pour ce modèle
  }
}
