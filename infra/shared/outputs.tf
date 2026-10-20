output "repository_url" {
  description = "Adresse du dépôt : cible de `docker push`."
  value       = module.registry.repository_url
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}

output "ci_plan_role_arn" {
  description = "Rôle des pull requests (workflow)."
  value       = module.github_oidc.plan_role_arn
}

output "ci_deploy_role_arn" {
  description = "Rôle de déploiement (workflow)."
  value       = module.github_oidc.deploy_role_arn
}
