# Couche `prod/agent`

L'agent LangGraph sur **AgentCore Runtime** en **prod** (module de couche [`layers/agent`](../../../layers/agent)) : l'image désignée par `image_tag`, construite et évaluée en dev (la prod ne construit jamais d'image), traces sans contenu ; le BFF est son seul appelant (ADR-0082, ADR-0098).

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |
| <a name="requirement_time"></a> [time](#requirement\_time) | ~> 0.14 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/agent | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_candidate_invoker_role_names"></a> [candidate\_invoker\_role\_names](#input\_candidate\_invoker\_role\_names) | Rôles autorisés, en plus du BFF, à appeler le Runtime pour évaluer la version candidate (endpoint DEFAULT) avant la bascule de « live » : le rôle de déploiement de la CI, en dev seulement (C3, ADR-0098). | `list(string)` | `[]` | no |
| <a name="input_endpoint_version"></a> [endpoint\_version](#input\_endpoint\_version) | Version servie par l'endpoint « live » ; null : la dernière. Retour arrière : -var endpoint\_version=3. | `string` | `null` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_image_tag"></a> [image\_tag](#input\_image\_tag) | Étiquette de l'image du Runtime (SHA du commit, scripts/push-image.sh runtime). Résolue en empreinte. | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_trace_content"></a> [trace\_content](#input\_trace\_content) | Garder le contenu des conversations dans les traces ; false : masqué avant l'envoi (ADR-0085). | `bool` | `false` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Voir le module de couche infra/layers/agent. |
| <a name="output_runtime_arn"></a> [runtime\_arn](#output\_runtime\_arn) | Voir le module de couche infra/layers/agent. |
| <a name="output_runtime_version"></a> [runtime\_version](#output\_runtime\_version) | Voir le module de couche infra/layers/agent. |
<!-- END_TF_DOCS -->
