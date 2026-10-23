output "function_name" {
  description = "Nom de la fonction."
  value       = aws_lambda_function.this.function_name
}

output "function_arn" {
  description = "ARN de la fonction."
  value       = aws_lambda_function.this.arn
}

output "function_url" {
  description = "Function URL (sur l'alias), à placer derrière CloudFront."
  value       = aws_lambda_function_url.this.function_url
}

output "alias_name" {
  description = "Alias servi par la Function URL."
  value       = aws_lambda_alias.live.name
}

output "role_name" {
  description = "Nom du rôle d'exécution."
  value       = aws_iam_role.this.name
}

output "log_group_name" {
  description = "Groupe de journaux."
  value       = aws_cloudwatch_log_group.this.name
}
