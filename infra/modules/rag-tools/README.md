# rag-tools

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
| <a name="provider_archive"></a> [archive](#provider\_archive) | 2.8.1 |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_cloudwatch_log_group.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_log_group) | resource |
| [aws_iam_role.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_lambda_function.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_function) | resource |
| [archive_file.package](https://registry.terraform.io/providers/hashicorp/archive/latest/docs/data-sources/file) | data source |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.permissions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_embedding_foundation_model_arn"></a> [embedding\_foundation\_model\_arn](#input\_embedding\_foundation\_model\_arn) | Modèle de fondation derrière le profil (ARN avec région eu-*). | `string` | n/a | yes |
| <a name="input_embedding_inference_profile_arns"></a> [embedding\_inference\_profile\_arns](#input\_embedding\_inference\_profile\_arns) | Profils d'inférence du modèle d'embedding : le profil d'application étiqueté et le profil système eu.… qu'il enveloppe. | `list(string)` | n/a | yes |
| <a name="input_environment_variables"></a> [environment\_variables](#input\_environment\_variables) | Configuration de la fonction (sans secret). | `map(string)` | `{}` | no |
| <a name="input_function_name"></a> [function\_name](#input\_function\_name) | Nom de la fonction Lambda (aussi nom du rôle IAM et du groupe de journaux). | `string` | n/a | yes |
| <a name="input_log_retention_days"></a> [log\_retention\_days](#input\_log\_retention\_days) | Conservation des journaux, en jours. | `number` | `14` | no |
| <a name="input_memory_size"></a> [memory\_size](#input\_memory\_size) | Mémoire, en Mo (aussi la part de processeur) : les outils ne font que des appels réseau. | `number` | `256` | no |
| <a name="input_package_name"></a> [package\_name](#input\_package\_name) | Nom du paquet Python dans le zip (le gestionnaire est <package\_name>.handler.handler). | `string` | `"rag_tools"` | no |
| <a name="input_permissions_boundary_arn"></a> [permissions\_boundary\_arn](#input\_permissions\_boundary\_arn) | Limite de permissions du rôle (ADR-0060). | `string` | n/a | yes |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées ; null : pas de réservation. | `number` | `null` | no |
| <a name="input_runtime"></a> [runtime](#input\_runtime) | Runtime Lambda (fournit boto3). | `string` | `"python3.13"` | no |
| <a name="input_source_dir"></a> [source\_dir](#input\_source\_dir) | Dossier du paquet Python (ses fichiers .py sont mis dans le zip). | `string` | n/a | yes |
| <a name="input_timeout"></a> [timeout](#input\_timeout) | Délai maximal, en secondes : au-delà des délais des clients AWS (3 s + 10 s, 2 tentatives). | `number` | `30` | no |
| <a name="input_vector_index_arn"></a> [vector\_index\_arn](#input\_vector\_index\_arn) | Index S3 Vectors lu par les outils (lecture seule). | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_function_arn"></a> [function\_arn](#output\_function\_arn) | ARN de la fonction (cible de la Gateway AgentCore en P8.2). |
| <a name="output_function_name"></a> [function\_name](#output\_function\_name) | Nom de la fonction. |
| <a name="output_log_group_name"></a> [log\_group\_name](#output\_log\_group\_name) | Groupe de journaux CloudWatch de la fonction. |
| <a name="output_package_sha256"></a> [package\_sha256](#output\_package\_sha256) | Empreinte du paquet déployé (base64) : change seulement si le code change. |
| <a name="output_role_name"></a> [role\_name](#output\_role\_name) | Nom du rôle d'exécution. |
<!-- END_TF_DOCS -->
