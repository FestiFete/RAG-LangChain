output "state_bucket" {
  description = "Bucket S3 qui stocke l'état Terraform (à utiliser dans le bloc backend de chaque couche)."
  value       = aws_s3_bucket.state.id
}

output "region" {
  description = "Région du bucket d'état."
  value       = var.region
}
