# Couche `dev/observability`

Métriques métier, alarmes, notifications et tableau de bord de l'environnement **dev** (module
[`observability`](../../../modules/observability/README.md)), à partir des contrats `/rag/dev/api/*` et
`/rag/dev/edge/*`. L'adresse des alertes est lue dans `/rag/shared/alert-email`, créé une fois hors de Terraform :

```bash
aws ssm put-parameter --name /rag/shared/alert-email --type String --value "adresse@exemple.fr"
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/observability init
terraform -chdir=infra/envs/dev/observability plan -out=obs.tfplan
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

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_budget_guard"></a> [budget\_guard](#module\_budget\_guard) | ../../../modules/budget-guard | n/a |
| <a name="module_observability"></a> [observability](#module\_observability) | ../../../modules/observability | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.contract](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |
| [aws_ssm_parameter.alert_email](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |
| [aws_ssm_parameter.api](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |
| [aws_ssm_parameter.edge](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_daily_cost_threshold_usd"></a> [daily\_cost\_threshold\_usd](#input\_daily\_cost\_threshold\_usd) | Alarme de coût Bedrock estimé, en dollars par 24 h (ADR-0053). | `number` | `1` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | `"dev"` | no |
| <a name="input_monthly_budget_usd"></a> [monthly\_budget\_usd](#input\_monthly\_budget\_usd) | Budget mensuel du compte, en dollars ; à 100 %, Bedrock est coupé pour la Lambda (ADR-0054). | `number` | `20` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_alarm_names"></a> [alarm\_names](#output\_alarm\_names) | Alarmes créées. |
| <a name="output_dashboard_url"></a> [dashboard\_url](#output\_dashboard\_url) | Tableau de bord CloudWatch. |
<!-- END_TF_DOCS -->
