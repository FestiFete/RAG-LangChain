output "gateway_url" {
  description = "Point d'entrée MCP de la Gateway."
  value       = module.gateway.gateway_url
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = module.contract.parameter_names
}
