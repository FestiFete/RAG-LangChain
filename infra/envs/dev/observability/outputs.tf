output "dashboard_url" {
  description = "Voir le module de couche infra/layers/observability."
  value       = module.layer.dashboard_url
}

output "alarm_names" {
  description = "Voir le module de couche infra/layers/observability."
  value       = module.layer.alarm_names
}
