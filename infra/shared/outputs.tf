output "repository_url" {
  description = "Adresse du dépôt de l'agent : cible de `docker push` (scripts/push-image.sh)."
  value       = module.agent_registry.repository_url
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = module.agent_registry_contract.parameter_names
}

output "ci_plan_role_arn" {
  description = "Rôle des pull requests (workflow)."
  value       = module.github_oidc.plan_role_arn
}

output "ci_deploy_role_arn" {
  description = "Rôle de déploiement (workflow)."
  value       = module.github_oidc.deploy_role_arn
}
