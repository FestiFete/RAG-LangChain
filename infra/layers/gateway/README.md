# gateway

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |
| <a name="requirement_time"></a> [time](#requirement\_time) | >= 0.13 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_ci"></a> [ci](#module\_ci) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_gateway"></a> [gateway](#module\_gateway) | ../../modules/agentcore-gateway | n/a |
| <a name="module_tools"></a> [tools](#module\_tools) | ../../modules/contract-read | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_gateway_url"></a> [gateway\_url](#output\_gateway\_url) | Point d'entrée MCP de la Gateway. |
<!-- END_TF_DOCS -->
