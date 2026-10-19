output "demo_url" {
  description = "Adresse publique de la démo."
  value       = "https://${module.frontend.distribution_domain}"
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}
