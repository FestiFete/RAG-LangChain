# Module `contract-read`

Lit le contrat d'une autre couche (même convention de chemin) ; les valeurs sont rendues non sensibles. (ADR-0063)

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.71.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_component"></a> [component](#input\_component) | Composant lu (api, vector-store, edge…) ; null : directement sous la portée. | `string` | `null` | no |
| <a name="input_keys"></a> [keys](#input\_keys) | Clés à lire. | `list(string)` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet (premier segment du chemin). | `string` | n/a | yes |
| <a name="input_scope"></a> [scope](#input\_scope) | Portée du contrat lu : un environnement (dev, prod), shared ou account. | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_values"></a> [values](#output\_values) | Valeurs lues, par clé. |
<!-- END_TF_DOCS -->
