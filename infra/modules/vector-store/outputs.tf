output "bucket_name" {
  description = "Nom du bucket de vecteurs."
  value       = aws_s3vectors_vector_bucket.this.vector_bucket_name
}

output "bucket_arn" {
  description = "ARN du bucket de vecteurs."
  value       = aws_s3vectors_vector_bucket.this.vector_bucket_arn
}

output "index_name" {
  description = "Nom de l'index."
  value       = aws_s3vectors_index.this.index_name
}

output "index_arn" {
  description = "ARN de l'index (pour les politiques IAM de la couche app)."
  value       = aws_s3vectors_index.this.index_arn
}

output "dimension" {
  description = "Dimension de l'index."
  value       = aws_s3vectors_index.this.dimension
}
