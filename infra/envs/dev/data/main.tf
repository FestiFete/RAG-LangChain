# Couche « data » de l'environnement : la base vectorielle et le CONTRAT publié pour les autres couches.

locals {
  prefix = "${var.project}-${var.environment}"
}

module "vector_store" {
  source = "../../../modules/vector-store"

  bucket_name     = "${local.prefix}-vectors"
  index_name      = "constitution-articles"
  dimension       = var.embedding_dimension
  distance_metric = "cosine"
  # Filtrables : article, texte, page (utilisés par get_article). Le reste sert à l'affichage.
  non_filterable_metadata_keys = ["_page_content", "titre", "pages", "alineas", "source"]
}

# --- Contrat inter-couches (ADR-0027) ---------------------------------------------------------------
# La couche « app » lit ces paramètres au lieu de dépendre de l'état Terraform de cette couche :
# les deux couches restent indépendantes. Valeurs non secrètes : type String.
locals {
  contract = {
    "bucket-name"     = module.vector_store.bucket_name
    "index-name"      = module.vector_store.index_name
    "index-arn"       = module.vector_store.index_arn
    "dimension"       = tostring(module.vector_store.dimension)
    "embedding-model" = var.embedding_model # l'index n'est valable que pour ce modèle
  }
}

resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = local.contract

  name        = "/${var.project}/${var.environment}/vector-store/${each.key}"
  description = "Contrat de la couche data (${var.environment}) : ${each.key}"
  type        = "String"
  value       = each.value
}
