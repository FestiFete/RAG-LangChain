# Le fournisseur marque toute valeur SSM comme sensible, même de type String. Les contrats sont NON secrets
# par conception : on le déclare, pour que le plan affiche les vraies valeurs et reste relisible.
output "values" {
  description = "Valeurs lues, par clé."
  value       = { for k, p in data.aws_ssm_parameter.this : k => nonsensitive(p.value) }
}
