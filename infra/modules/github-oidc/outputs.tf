output "provider_arn" {
  description = "Fournisseur OIDC de GitHub Actions."
  value       = aws_iam_openid_connect_provider.github.arn
}

output "plan_role_arn" {
  description = "Rôle des pull requests (terraform plan, lecture seule) : à mettre dans le workflow."
  value       = aws_iam_role.plan.arn
}

output "deploy_role_arn" {
  description = "Rôle de déploiement (environnements protégés) : à mettre dans le workflow."
  value       = aws_iam_role.deploy.arn
}
