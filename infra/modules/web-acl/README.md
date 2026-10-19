# Module `web-acl`

Pare-feu applicatif **AWS WAF** de portée `CLOUDFRONT` (ADR-0051). L'appelant fournit un fournisseur
AWS en **us-east-1** (`providers = { aws = aws.us_east_1 }`). Compatible avec le forfait CloudFront gratuit
(5 règles au plus, pas de filtre « byte match ») :

| Priorité | Règle | Effet |
|---|---|---|
| 0 | `AWSManagedRulesAmazonIpReputationList` | bloque les adresses réputées malveillantes |
| 1 | `rate-limit` | bloque une IP au-delà de `rate_limit` requêtes (tous chemins) par fenêtre |
| 2 | `AWSManagedRulesCommonRuleSet` | règles OWASP courantes |
| 3 | `AWSManagedRulesKnownBadInputsRuleSet` | charges malveillantes connues |

```hcl
module "waf" {
  source    = "../../../modules/web-acl"
  providers = { aws = aws.us_east_1 }
  name      = "rag-dev-web"
}
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.69.1 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_wafv2_web_acl.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/wafv2_web_acl) | resource |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_name"></a> [name](#input\_name) | Nom du web ACL (et préfixe des métriques CloudWatch). | `string` | n/a | yes |
| <a name="input_rate_limit"></a> [rate\_limit](#input\_rate\_limit) | Requêtes autorisées par adresse IP sur la fenêtre (tous chemins) ; au-delà, l'IP est bloquée tant qu'elle dépasse. | `number` | `30` | no |
| <a name="input_rate_window_seconds"></a> [rate\_window\_seconds](#input\_rate\_window\_seconds) | Fenêtre d'évaluation des limites de débit, en secondes. | `number` | `300` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_arn"></a> [arn](#output\_arn) | ARN du web ACL (à associer à la distribution CloudFront). |
| <a name="output_capacity"></a> [capacity](#output\_capacity) | Unités de capacité WAF (WCU) consommées. |
| <a name="output_name"></a> [name](#output\_name) | Nom du web ACL (dimensions des métriques CloudWatch). |
<!-- END_TF_DOCS -->
