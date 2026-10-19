output "demo_url" {
  description = "Adresse publique de la démo."
  value       = "https://${module.frontend.distribution_domain}"
}

output "contract_parameters" {
  description = "Paramètres SSM publiés pour les autres couches."
  value       = [for p in aws_ssm_parameter.contract : p.name]
}

output "waf_capacity" {
  description = "Unités de capacité WAF consommées par le web ACL."
  value       = module.waf.capacity
}

output "pricing_plan_status" {
  description = "État de l'abonnement au forfait CloudFront."
  value       = one(aws_pricingplanmanager_subscription.cloudfront[*].status)
}
