# Module `contract-publish`

Publie le contrat d'une couche dans SSM (`/<projet>/<portée>/<composant>/<clé>`), en `String` non secret. (ADR-0063)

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
| [aws_ssm_parameter.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_component"></a> [component](#input\_component) | Composant publié (api, vector-store, edge…) ; null : directement sous la portée. | `string` | `null` | no |
| <a name="input_description"></a> [description](#input\_description) | Début de la description de chaque paramètre (suivi de « : <clé> »). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet (premier segment du chemin). | `string` | n/a | yes |
| <a name="input_scope"></a> [scope](#input\_scope) | Portée : un environnement (dev, prod), shared ou account. | `string` | n/a | yes |
| <a name="input_values"></a> [values](#input\_values) | Clés et valeurs publiées (non secrètes). | `map(string)` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_parameter_names"></a> [parameter\_names](#output\_parameter\_names) | Noms complets des paramètres publiés. |
| <a name="output_path"></a> [path](#output\_path) | Chemin commun des paramètres publiés. |
<!-- END_TF_DOCS -->
