output "function_name" {
  description = "Nom de la Lambda d'outils."
  value       = module.tools.function_name
}

output "package_sha256" {
  description = "Empreinte du paquet déployé."
  value       = module.tools.package_sha256
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = module.contract.parameter_names
}
