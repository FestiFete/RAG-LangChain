output "repository_name" {
  description = "Nom du dépôt."
  value       = aws_ecr_repository.this.name
}

output "repository_arn" {
  description = "ARN du dépôt (pour les politiques IAM du déploiement)."
  value       = aws_ecr_repository.this.arn
}

output "repository_url" {
  description = "Adresse du dépôt (<compte>.dkr.ecr.<région>.amazonaws.com/<nom>), cible de `docker push`."
  value       = aws_ecr_repository.this.repository_url
}

output "registry_id" {
  description = "Identifiant du registre (numéro du compte)."
  value       = aws_ecr_repository.this.registry_id
}
