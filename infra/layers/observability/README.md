# `layers/observability`

Module de couche `observability` : alarmes, notifications et tableau de bord. Appelé par les racines `infra/envs/<env>/…` (ADR-0063), qui ne fournissent que des valeurs.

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

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_agent"></a> [agent](#module\_agent) | ../../modules/contract-read | n/a |
| <a name="module_api"></a> [api](#module\_api) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_edge"></a> [edge](#module\_edge) | ../../modules/contract-read | n/a |
| <a name="module_observability"></a> [observability](#module\_observability) | ../../modules/observability | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.alert_email](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_api_component"></a> [api\_component](#input\_api\_component) | Contrat de la fonction derrière /api/* : « api » (ancienne Lambda d'agent) ou « bff » (BFF devant AgentCore Runtime, P8.6c, ADR-0083). Revenir en arrière = changer cette valeur. | `string` | `"api"` | no |
| <a name="input_daily_cost_threshold_usd"></a> [daily\_cost\_threshold\_usd](#input\_daily\_cost\_threshold\_usd) | Alarme de coût Bedrock estimé, en dollars par 24 h (ADR-0053). | `number` | `1` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_alarm_names"></a> [alarm\_names](#output\_alarm\_names) | Alarmes créées. |
| <a name="output_dashboard_url"></a> [dashboard\_url](#output\_dashboard\_url) | Tableau de bord CloudWatch. |
<!-- END_TF_DOCS -->
