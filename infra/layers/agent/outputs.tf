output "runtime_arn" {
  description = "ARN du Runtime (InvokeAgentRuntime)."
  value       = module.runtime.runtime_arn
}

output "runtime_version" {
  description = "Dernière version du Runtime."
  value       = module.runtime.runtime_version
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = module.contract.parameter_names
}
