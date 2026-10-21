output "distribution_id" {
  description = "Identifiant de la distribution (invalidations, métriques)."
  value       = aws_cloudfront_distribution.this.id
}

output "distribution_arn" {
  description = "ARN de la distribution."
  value       = aws_cloudfront_distribution.this.arn
}

output "distribution_domain" {
  description = "Adresse publique de la démo (*.cloudfront.net)."
  value       = aws_cloudfront_distribution.this.domain_name
}

output "bucket_name" {
  description = "Bucket privé de la page."
  value       = aws_s3_bucket.site.id
}
