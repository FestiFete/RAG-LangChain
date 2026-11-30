# gateway

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |
| <a name="requirement_time"></a> [time](#requirement\_time) | >= 0.13 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_ci"></a> [ci](#module\_ci) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_gateway"></a> [gateway](#module\_gateway) | ../../modules/agentcore-gateway | n/a |
| <a name="module_tools"></a> [tools](#module\_tools) | ../../modules/contract-read | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_bedrockagentcore_policy.tools](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_policy) | resource |
| [aws_iam_role.tester](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.tester](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.tester](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.tester_assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_policy_engine_mode"></a> [policy\_engine\_mode](#input\_policy\_engine\_mode) | Mode du moteur de politiques Cedar : ENFORCE, ou LOG\_ONLY pour essayer une politique sans l'imposer. | `string` | `"ENFORCE"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_tester_permission_set"></a> [tester\_permission\_set](#input\_tester\_permission\_set) | Jeu de permissions IAM Identity Center dont les sessions peuvent endosser le rôle testeur (ex. AdministratorAccess). null : pas de rôle testeur (prod). | `string` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_gateway_url"></a> [gateway\_url](#output\_gateway\_url) | Point d'entrée MCP de la Gateway. |
<!-- END_TF_DOCS -->
