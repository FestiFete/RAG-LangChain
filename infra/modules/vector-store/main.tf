# Module « vector-store » : un bucket S3 Vectors et un index (ADR-0023, ADR-0037).
# Il ne connaît ni l'environnement ni le compte : tout lui est passé en paramètres.

resource "aws_s3vectors_vector_bucket" "this" {
  vector_bucket_name = var.bucket_name
  force_destroy      = var.force_destroy

  encryption_configuration = [{
    sse_type    = "AES256" # SSE-S3 : les vecteurs et le texte d'un corpus public ne justifient pas une clé KMS
    kms_key_arn = null
  }]
}

resource "aws_s3vectors_index" "this" {
  vector_bucket_name = aws_s3vectors_vector_bucket.this.vector_bucket_name
  index_name         = var.index_name
  data_type          = "float32"
  dimension          = var.dimension
  distance_metric    = var.distance_metric

  # Les métadonnées filtrables ont une taille limitée par vecteur : seules celles qui servent aux filtres
  # (article, texte, page) le restent ; le texte du chunk et les détails d'affichage ne sont pas filtrables.
  metadata_configuration {
    non_filterable_metadata_keys = var.non_filterable_metadata_keys
  }

  # Changer de modèle, de dimension ou de métrique REMPLACE l'index : il renaîtrait vide, et l'API refuserait
  # toutes les questions jusqu'à une nouvelle ingestion (constat d'audit REL-F3). Terraform refuse donc de le
  # détruire ; une migration se fait par un nouvel index, alimenté puis désigné dans le contrat (ADR-0064).
  lifecycle {
    prevent_destroy = true
  }
}
