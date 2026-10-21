output "alerts_topic_arn" {
  description = "Sujet SNS des alertes (aussi utilisé par les budgets, P5.3)."
  value       = aws_sns_topic.alerts.arn
}

output "dashboard_name" {
  description = "Nom du tableau de bord CloudWatch."
  value       = aws_cloudwatch_dashboard.this.dashboard_name
}

output "metrics_namespace" {
  description = "Espace des métriques métier tirées des journaux."
  value       = local.namespace
}

output "alarm_names" {
  description = "Alarmes créées."
  value = [for a in [
    aws_cloudwatch_metric_alarm.lambda_errors, aws_cloudwatch_metric_alarm.internal_errors,
    aws_cloudwatch_metric_alarm.upstream_unavailable,
    aws_cloudwatch_metric_alarm.throttles, aws_cloudwatch_metric_alarm.duration_p95,
    aws_cloudwatch_metric_alarm.invocations, aws_cloudwatch_metric_alarm.daily_cost,
  ] : a.alarm_name]
}
