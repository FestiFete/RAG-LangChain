output "repository_url" {
  description = "Adresse du dépôt : cible de `docker push`."
  value       = module.registry.repository_url
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}
