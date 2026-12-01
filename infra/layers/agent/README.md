# agent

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
| <a name="module_gateway"></a> [gateway](#module\_gateway) | ../../modules/contract-read | n/a |
| <a name="module_registry"></a> [registry](#module\_registry) | ../../modules/contract-read | n/a |
| <a name="module_runtime"></a> [runtime](#module\_runtime) | ../../modules/agent-runtime | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_bedrock_inference_profile.llm](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrock_inference_profile) | resource |
| [aws_bedrockagentcore_memory.conversation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_memory) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_ecr_image.agent](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ecr_image) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_candidate_invoker_role_names"></a> [candidate\_invoker\_role\_names](#input\_candidate\_invoker\_role\_names) | Rôles autorisés, en plus du BFF, à appeler le Runtime pour évaluer la version candidate (endpoint DEFAULT) avant la bascule de « live » : le rôle de déploiement de la CI, en dev seulement (C3, ADR-0098). | `list(string)` | `[]` | no |
| <a name="input_endpoint_version"></a> [endpoint\_version](#input\_endpoint\_version) | Version servie par l'endpoint « live » ; null : la dernière (retour arrière). | `string` | `null` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_image_tag"></a> [image\_tag](#input\_image\_tag) | Étiquette de l'image du Runtime (SHA du commit, ADR-0045). Résolue en empreinte avant le déploiement. | `string` | n/a | yes |
| <a name="input_llm_model"></a> [llm\_model](#input\_llm\_model) | Profil d'inférence du modèle de génération (ADR-0038), le même que la Lambda. | `string` | `"eu.anthropic.claude-haiku-4-5-20251001-v1:0"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | n/a | yes |
| <a name="input_trace_content"></a> [trace\_content](#input\_trace\_content) | Garder le contenu des conversations dans les traces (dev : comprendre, évaluer) ; false : masqué avant l'envoi (prod, ADR-0085). | `bool` | `false` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_runtime_arn"></a> [runtime\_arn](#output\_runtime\_arn) | ARN du Runtime (InvokeAgentRuntime). |
| <a name="output_runtime_version"></a> [runtime\_version](#output\_runtime\_version) | Dernière version du Runtime. |
<!-- END_TF_DOCS -->
