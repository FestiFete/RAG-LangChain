output "arn" {
  description = "ARN du web ACL (à associer à la distribution CloudFront)."
  value       = aws_wafv2_web_acl.this.arn
}

output "name" {
  description = "Nom du web ACL (dimensions des métriques CloudWatch)."
  value       = aws_wafv2_web_acl.this.name
}

output "capacity" {
  description = "Unités de capacité WAF (WCU) consommées."
  value       = aws_wafv2_web_acl.this.capacity
}
