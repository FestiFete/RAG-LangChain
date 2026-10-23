# `layers/edge`

Module de couche `edge` : CloudFront, WAF, forfait et page ; attend les fournisseurs `aws` et `aws.us_east_1`. Appelé par les racines `infra/envs/<env>/…` (ADR-0063), qui ne fournissent que des valeurs.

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
| <a name="provider_aws.us_east_1"></a> [aws.us\_east\_1](#provider\_aws.us\_east\_1) | 6.69.1 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_api"></a> [api](#module\_api) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_frontend"></a> [frontend](#module\_frontend) | ../../modules/frontend | n/a |
| <a name="module_waf"></a> [waf](#module\_waf) | ../../modules/web-acl | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_pricingplanmanager_subscription.cloudfront](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/pricingplanmanager_subscription) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_api_component"></a> [api\_component](#input\_api\_component) | Contrat de la fonction derrière /api/* : « api » (ancienne Lambda d'agent) ou « bff » (BFF devant AgentCore Runtime, P8.6c, ADR-0083). Revenir en arrière = changer cette valeur. | `string` | `"api"` | no |
| <a name="input_api_function_alias"></a> [api\_function\_alias](#input\_api\_function\_alias) | Alias de la Lambda servi par sa Function URL : même valeur que alias\_name du module rag-api (« live », ADR-0065). | `string` | `"live"` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_pricing_plan_tier"></a> [pricing\_plan\_tier](#input\_pricing\_plan\_tier) | Forfait CloudFront à prix fixe (FREE, PRO…) ; null = paiement à l'usage (ADR-0051). | `string` | `"FREE"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_rate_limit"></a> [rate\_limit](#input\_rate\_limit) | Requêtes autorisées par adresse IP sur 5 minutes, tous chemins (ADR-0051) : une visite = 3 requêtes, puis 1 par question. | `number` | `30` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_demo_url"></a> [demo\_url](#output\_demo\_url) | Adresse publique de la démo. |
| <a name="output_pricing_plan_status"></a> [pricing\_plan\_status](#output\_pricing\_plan\_status) | État de l'abonnement au forfait CloudFront. |
| <a name="output_waf_capacity"></a> [waf\_capacity](#output\_waf\_capacity) | Unités de capacité WAF consommées par le web ACL. |
<!-- END_TF_DOCS -->
