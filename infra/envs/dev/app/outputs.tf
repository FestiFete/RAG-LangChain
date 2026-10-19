output "function_url" {
  description = "Function URL (appel signé SigV4 obligatoire)."
  value       = module.api.function_url
}

output "image_uri" {
  description = "Image déployée, désignée par empreinte."
  value       = local.image_uri
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}
