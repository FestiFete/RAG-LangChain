output "path" {
  description = "Chemin commun des paramètres publiés."
  value       = local.path
}

output "parameter_names" {
  description = "Noms complets des paramètres publiés."
  value       = [for p in aws_ssm_parameter.this : p.name]
}
