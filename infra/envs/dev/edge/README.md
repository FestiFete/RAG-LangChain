# Couche `dev/edge`

La façade publique de l'environnement **dev** (module [`frontend`](../../../modules/frontend/README.md)) :
CloudFront, bucket privé de la page (`web/`), OAC vers S3 et vers la Function URL lue dans le contrat
`/rag/dev/api/*`. Publie `/rag/dev/edge/*`.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/edge init
terraform -chdir=infra/envs/dev/edge plan -out=edge.tfplan
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.69.1 |
| <a name="provider_aws.us_east_1"></a> [aws.us\_east\_1](#provider\_aws.us\_east\_1) | 6.69.1 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_frontend"></a> [frontend](#module\_frontend) | ../../../modules/frontend | n/a |
| <a name="module_waf"></a> [waf](#module\_waf) | ../../../modules/web-acl | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_pricingplanmanager_subscription.cloudfront](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/pricingplanmanager_subscription) | resource |
| [aws_ssm_parameter.contract](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_ssm_parameter.api](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_pricing_plan_tier"></a> [pricing\_plan\_tier](#input\_pricing\_plan\_tier) | Forfait CloudFront à prix fixe (FREE, PRO…) ; null = paiement à l'usage (ADR-0051). | `string` | `"FREE"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_rate_limit"></a> [rate\_limit](#input\_rate\_limit) | Requêtes autorisées par adresse IP sur 5 minutes, tous chemins (ADR-0051) : une visite = 3 requêtes, puis 1 par question. | `number` | `30` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). CloudFront est mondial ; le bucket et la Lambda sont dans cette région. | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_demo_url"></a> [demo\_url](#output\_demo\_url) | Adresse publique de la démo. |
| <a name="output_pricing_plan_status"></a> [pricing\_plan\_status](#output\_pricing\_plan\_status) | État de l'abonnement au forfait CloudFront. |
| <a name="output_waf_capacity"></a> [waf\_capacity](#output\_waf\_capacity) | Unités de capacité WAF consommées par le web ACL. |
<!-- END_TF_DOCS -->
