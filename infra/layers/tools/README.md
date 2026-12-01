# tools

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_archive"></a> [archive](#requirement\_archive) | >= 2.8 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_ci"></a> [ci](#module\_ci) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_tools"></a> [tools](#module\_tools) | ../../modules/rag-tools | n/a |
| <a name="module_vector_store"></a> [vector\_store](#module\_vector\_store) | ../../modules/contract-read | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_bedrock_inference_profile.embedding](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrock_inference_profile) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées de la Lambda d'outils ; null : pas de réservation. | `number` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_function_name"></a> [function\_name](#output\_function\_name) | Nom de la Lambda d'outils. |
| <a name="output_package_sha256"></a> [package\_sha256](#output\_package\_sha256) | Empreinte du paquet déployé. |
<!-- END_TF_DOCS -->
