output "dashboard_url" {
  description = "Tableau de bord CloudWatch."
  value       = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards/dashboard/${module.observability.dashboard_name}"
}

output "alarm_names" {
  description = "Alarmes créées."
  value       = module.observability.alarm_names
}
