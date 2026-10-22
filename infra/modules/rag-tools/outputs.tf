output "function_name" {
  description = "Nom de la fonction."
  value       = aws_lambda_function.this.function_name
}

output "function_arn" {
  description = "ARN de la fonction (cible de la Gateway AgentCore en P8.2)."
  value       = aws_lambda_function.this.arn
}

output "role_name" {
  description = "Nom du rôle d'exécution."
  value       = aws_iam_role.this.name
}

output "log_group_name" {
  description = "Groupe de journaux CloudWatch de la fonction."
  value       = aws_cloudwatch_log_group.this.name
}

output "package_sha256" {
  description = "Empreinte du paquet déployé (base64) : change seulement si le code change."
  value       = data.archive_file.package.output_base64sha256
}
