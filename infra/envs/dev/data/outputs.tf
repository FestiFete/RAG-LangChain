output "vector_bucket_name" {
  description = "Nom du bucket de vecteurs."
  value       = module.vector_store.bucket_name
}

output "vector_index_name" {
  description = "Nom de l'index."
  value       = module.vector_store.index_name
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}
