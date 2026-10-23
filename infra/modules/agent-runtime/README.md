# agent-runtime

L'agent sur AgentCore Runtime : rôle d'exécution au moindre privilège (son image, ses journaux, Bedrock par les
profils `eu.`, la Gateway), le Runtime (image par empreinte, réseau public, sessions courtes) et l'endpoint `live`
(P8.5c, ADR-0080).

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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.69.1 |
| <a name="provider_terraform"></a> [terraform](#provider\_terraform) | n/a |
| <a name="provider_time"></a> [time](#provider\_time) | 0.14.2 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_bedrockagentcore_agent_runtime.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_agent_runtime) | resource |
| [aws_bedrockagentcore_agent_runtime_endpoint.live](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_agent_runtime_endpoint) | resource |
| [aws_bedrockagentcore_resource_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_resource_policy) | resource |
| [aws_iam_role.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [terraform_data.log_retention](https://registry.terraform.io/providers/hashicorp/terraform/latest/docs/resources/data) | resource |
| [time_sleep.role_propagation](https://registry.terraform.io/providers/hashicorp/time/latest/docs/resources/sleep) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.permissions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.resource](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_region.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/region) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_allowed_invoker_arns"></a> [allowed\_invoker\_arns](#input\_allowed\_invoker\_arns) | ARN des SEULS rôles autorisés à appeler le Runtime (aws:PrincipalArn) ; ils peuvent ne pas exister encore. Tous les autres sont refusés, administrateur compris. | `list(string)` | n/a | yes |
| <a name="input_bedrock_foundation_model_arns"></a> [bedrock\_foundation\_model\_arns](#input\_bedrock\_foundation\_model\_arns) | Modèles derrière ces profils (eu-*), appelables seulement PAR un profil. | `list(string)` | n/a | yes |
| <a name="input_bedrock_inference_profile_arns"></a> [bedrock\_inference\_profile\_arns](#input\_bedrock\_inference\_profile\_arns) | Profils d'inférence (eu.…) que l'agent peut appeler. | `list(string)` | n/a | yes |
| <a name="input_description"></a> [description](#input\_description) | Description du Runtime. | `string` | `null` | no |
| <a name="input_endpoint_name"></a> [endpoint\_name](#input\_endpoint\_name) | Nom de l'endpoint servi au public. | `string` | `"live"` | no |
| <a name="input_endpoint_version"></a> [endpoint\_version](#input\_endpoint\_version) | Version servie par l'endpoint ; null : la dernière (retour arrière : une version précédente, ex. « 3 »). | `string` | `null` | no |
| <a name="input_environment_variables"></a> [environment\_variables](#input\_environment\_variables) | Configuration du paquet (rag\_app.config, préfixe RAG\_). | `map(string)` | `{}` | no |
| <a name="input_gateway_arn"></a> [gateway\_arn](#input\_gateway\_arn) | ARN de la Gateway d'outils : la seule que le rôle peut appeler. | `string` | n/a | yes |
| <a name="input_idle_session_timeout_s"></a> [idle\_session\_timeout\_s](#input\_idle\_session\_timeout\_s) | Arrêt d'une session inactive, en secondes (60 à 28 800 ; 900 par défaut chez AWS). | `number` | `300` | no |
| <a name="input_image_uri"></a> [image\_uri](#input\_image\_uri) | Image du conteneur, par empreinte (<dépôt>@sha256:…), ARM64. | `string` | n/a | yes |
| <a name="input_log_retention_days"></a> [log\_retention\_days](#input\_log\_retention\_days) | Conservation des journaux du Runtime (sortie du conteneur, journaux OTLP), en jours. | `number` | `14` | no |
| <a name="input_max_lifetime_s"></a> [max\_lifetime\_s](#input\_max\_lifetime\_s) | Durée de vie maximale d'une session, en secondes (60 à 28 800 ; au moins le délai d'inactivité). | `number` | `3600` | no |
| <a name="input_memory_arn"></a> [memory\_arn](#input\_memory\_arn) | ARN de la mémoire de la conversation (AgentCore Memory) ; null : pas de mémoire. | `string` | `null` | no |
| <a name="input_name"></a> [name](#input\_name) | Nom du Runtime (lettres, chiffres et « \_ », 48 au plus). Préfixe de son identifiant et de ses journaux. | `string` | n/a | yes |
| <a name="input_permissions_boundary_arn"></a> [permissions\_boundary\_arn](#input\_permissions\_boundary\_arn) | Limite de permissions du rôle (ADR-0060). | `string` | n/a | yes |
| <a name="input_repository_arn"></a> [repository\_arn](#input\_repository\_arn) | ARN du dépôt ECR : le seul que le rôle peut lire. | `string` | n/a | yes |
| <a name="input_role_name"></a> [role\_name](#input\_role\_name) | Nom du rôle d'exécution. Doit être celui que la Gateway accepte d'avance (ADR-0075). | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_endpoint_arn"></a> [endpoint\_arn](#output\_endpoint\_arn) | ARN de l'endpoint servi au public. |
| <a name="output_endpoint_name"></a> [endpoint\_name](#output\_endpoint\_name) | Nom de l'endpoint servi au public (qualificatif d'InvokeAgentRuntime). |
| <a name="output_log_group_name"></a> [log\_group\_name](#output\_log\_group\_name) | Groupe de journaux de l'endpoint servi au public (créé par AgentCore : « <identifiant>-<endpoint> »). |
| <a name="output_role_name"></a> [role\_name](#output\_role\_name) | Nom du rôle d'exécution. |
| <a name="output_runtime_arn"></a> [runtime\_arn](#output\_runtime\_arn) | ARN du Runtime (InvokeAgentRuntime). |
| <a name="output_runtime_id"></a> [runtime\_id](#output\_runtime\_id) | Identifiant du Runtime (« <nom>-<suffixe> »). |
| <a name="output_runtime_version"></a> [runtime\_version](#output\_runtime\_version) | Dernière version du Runtime. |
<!-- END_TF_DOCS -->
