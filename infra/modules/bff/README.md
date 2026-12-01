# bff

Le BFF : une Lambda mince (zip) entre CloudFront et l'agent sur AgentCore Runtime, de même forme que l'ancienne
Lambda d'agent (alias `live`, Function URL `AWS_IAM` sur l'alias) ; son rôle ne peut qu'appeler l'endpoint `live`
du Runtime (P8.6b, ADR-0082).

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
| [aws_lambda_alias.live](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_alias) | resource |
| [aws_lambda_function.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_function) | resource |
| [aws_lambda_function_url.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_function_url) | resource |
| [archive_file.package](https://registry.terraform.io/providers/hashicorp/archive/latest/docs/data-sources/file) | data source |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.permissions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_alias_name"></a> [alias\_name](#input\_alias\_name) | Alias servi par la Function URL. | `string` | `"live"` | no |
| <a name="input_function_name"></a> [function\_name](#input\_function\_name) | Nom de la fonction Lambda (aussi nom du rôle IAM, que le Runtime accepte d'avance, et du groupe de journaux). | `string` | n/a | yes |
| <a name="input_guardrail"></a> [guardrail](#input\_guardrail) | Filtre d'attaques de prompt appliqué à la question (C2, ADR-0096) : identifiant, version publiée, mode (detect ou block) et ressources de bedrock:ApplyGuardrail ; null : pas de filtre. | <pre>object({<br/>    id            = string<br/>    version       = string<br/>    mode          = string<br/>    resource_arns = list(string)<br/>  })</pre> | `null` | no |
| <a name="input_log_retention_days"></a> [log\_retention\_days](#input\_log\_retention\_days) | Conservation des journaux, en jours. | `number` | `14` | no |
| <a name="input_memory_size"></a> [memory\_size](#input\_memory\_size) | Mémoire, en Mo (aussi la part de processeur) : le BFF ne fait qu'un appel réseau. | `number` | `256` | no |
| <a name="input_package_name"></a> [package\_name](#input\_package\_name) | Nom du paquet Python dans le zip (le gestionnaire est <package\_name>.handler.handler). | `string` | `"rag_bff"` | no |
| <a name="input_permissions_boundary_arn"></a> [permissions\_boundary\_arn](#input\_permissions\_boundary\_arn) | Limite de permissions du rôle (ADR-0060). | `string` | n/a | yes |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées (questions traitées en même temps) ; null : pas de réservation. | `number` | `null` | no |
| <a name="input_runtime"></a> [runtime](#input\_runtime) | Runtime Lambda (fournit boto3). | `string` | `"python3.13"` | no |
| <a name="input_runtime_arn"></a> [runtime\_arn](#input\_runtime\_arn) | ARN du Runtime de l'agent : le seul que le BFF peut appeler. | `string` | n/a | yes |
| <a name="input_runtime_qualifier"></a> [runtime\_qualifier](#input\_runtime\_qualifier) | Endpoint du Runtime appelé. | `string` | `"live"` | no |
| <a name="input_source_dir"></a> [source\_dir](#input\_source\_dir) | Dossier du paquet Python (ses fichiers .py sont mis dans le zip). | `string` | n/a | yes |
| <a name="input_timeout"></a> [timeout](#input\_timeout) | Délai maximal, en secondes ; le délai de lecture du Runtime est 5 s de moins (le BFF répond avant d'être coupé). | `number` | `30` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_alias_name"></a> [alias\_name](#output\_alias\_name) | Alias servi par la Function URL. |
| <a name="output_function_arn"></a> [function\_arn](#output\_function\_arn) | ARN de la fonction. |
| <a name="output_function_name"></a> [function\_name](#output\_function\_name) | Nom de la fonction. |
| <a name="output_function_url"></a> [function\_url](#output\_function\_url) | Function URL (sur l'alias), à placer derrière CloudFront. |
| <a name="output_log_group_name"></a> [log\_group\_name](#output\_log\_group\_name) | Groupe de journaux. |
| <a name="output_role_name"></a> [role\_name](#output\_role\_name) | Nom du rôle d'exécution. |
<!-- END_TF_DOCS -->
