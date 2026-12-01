output "function_url" {
  description = "Function URL du BFF (AWS_IAM : seul un appel signé passe)."
  value       = module.bff.function_url
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = module.contract.parameter_names
}
