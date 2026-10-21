output "function_name" {
  description = "Nom de la fonction."
  value       = aws_lambda_function.this.function_name
}

output "function_arn" {
  description = "ARN de la fonction (autorisation d'invocation par CloudFront en P4)."
  value       = aws_lambda_function.this.arn
}

output "function_url" {
  description = "Adresse de la Function URL (appel signé SigV4 obligatoire)."
  value       = aws_lambda_function_url.this.function_url
}

output "role_name" {
  description = "Nom du rôle d'exécution (cible du coupe-circuit budgétaire en P5)."
  value       = aws_iam_role.this.name
}

output "role_arn" {
  description = "ARN du rôle d'exécution."
  value       = aws_iam_role.this.arn
}

output "log_group_name" {
  description = "Groupe de journaux CloudWatch de la fonction."
  value       = aws_cloudwatch_log_group.this.name
}

output "alias_name" {
  description = "Alias servi par la Function URL ; la CI le déplace vers la version évaluée."
  value       = aws_lambda_alias.live.name
}

output "published_version" {
  description = "Dernière version publiée (candidate, pas forcément servie)."
  value       = aws_lambda_function.this.version
}
