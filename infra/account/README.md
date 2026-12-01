# account

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_budget_guard"></a> [budget\_guard](#module\_budget\_guard) | ../modules/budget-guard | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../modules/contract-publish | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ce_anomaly_monitor.project](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ce_anomaly_monitor) | resource |
| [aws_ce_anomaly_subscription.project](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ce_anomaly_subscription) | resource |
| [aws_ce_cost_allocation_tag.project](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ce_cost_allocation_tag) | resource |
| [aws_cloudtrail.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudtrail) | resource |
| [aws_cloudwatch_log_resource_policy.xray_spans](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_log_resource_policy) | resource |
| [aws_s3_bucket.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket) | resource |
| [aws_s3_bucket_lifecycle_configuration.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_lifecycle_configuration) | resource |
| [aws_s3_bucket_ownership_controls.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_ownership_controls) | resource |
| [aws_s3_bucket_policy.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_policy) | resource |
| [aws_s3_bucket_public_access_block.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_public_access_block) | resource |
| [aws_s3_bucket_server_side_encryption_configuration.trail](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_server_side_encryption_configuration) | resource |
| [aws_sns_topic.budget](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic) | resource |
| [aws_sns_topic_policy.budget](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic_policy) | resource |
| [aws_sns_topic_subscription.email](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic_subscription) | resource |
| [aws_xray_indexing_rule.default](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/xray_indexing_rule) | resource |
| [aws_xray_trace_segment_destination.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/xray_trace_segment_destination) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.budget_topic](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.trail_bucket](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.xray_spans](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_region.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/region) | data source |
| [aws_ssm_parameter.alert_email](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |
| [aws_ssm_parameters_by_path.contracts](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameters_by_path) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_anomaly_threshold_usd"></a> [anomaly\_threshold\_usd](#input\_anomaly\_threshold\_usd) | Impact total, en dollars, à partir duquel une anomalie de coût du projet est signalée (budget : 20 $ par mois). | `number` | `2` | no |
| <a name="input_bedrock_components"></a> [bedrock\_components](#input\_bedrock\_components) | Couches dont le rôle appelle Bedrock : agent (AgentCore Runtime), tools (embeddings de la recherche). L'ancienne Lambda (api) est retirée (ADR-0089). | `list(string)` | <pre>[<br/>  "agent",<br/>  "tools"<br/>]</pre> | no |
| <a name="input_cost_allocation_tags"></a> [cost\_allocation\_tags](#input\_cost\_allocation\_tags) | Étiquettes posées par toutes les couches (default\_tags), activées pour la répartition des coûts (C1, ADR-0093). | `list(string)` | <pre>[<br/>  "Project",<br/>  "Environment",<br/>  "Component"<br/>]</pre> | no |
| <a name="input_environments"></a> [environments](#input\_environments) | Environnements dont les rôles qui appellent Bedrock sont protégés par le coupe-circuit (contrats /<projet>/<env>/<composant>/role-name, voir bedrock\_components). | `list(string)` | <pre>[<br/>  "dev",<br/>  "prod"<br/>]</pre> | no |
| <a name="input_monthly_budget_usd"></a> [monthly\_budget\_usd](#input\_monthly\_budget\_usd) | Budget mensuel du compte, en dollars ; à 100 %, Bedrock est coupé pour les rôles protégés de chaque environnement (ADR-0054). | `number` | `20` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom du projet, préfixe des ressources. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS principale. | `string` | `"eu-west-3"` | no |
| <a name="input_runtime_caller_components"></a> [runtime\_caller\_components](#input\_runtime\_caller\_components) | Couches dont le rôle appelle le Runtime AgentCore : le coupe-circuit leur retire aussi InvokeAgentRuntime (C1, ADR-0093). | `list(string)` | <pre>[<br/>  "bff"<br/>]</pre> | no |
| <a name="input_trace_indexing_percent"></a> [trace\_indexing\_percent](#input\_trace\_indexing\_percent) | Part des traces indexées pour la recherche (X-Ray trace summaries) ; 1 % est gratuit. | `number` | `1` | no |
| <a name="input_trail_retention_days"></a> [trail\_retention\_days](#input\_trail\_retention\_days) | Conservation des fichiers de la piste CloudTrail, en jours (P8.10, ADR-0087). | `number` | `90` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_budget_name"></a> [budget\_name](#output\_budget\_name) | Budget mensuel du compte. |
| <a name="output_protected_role_names"></a> [protected\_role\_names](#output\_protected\_role\_names) | Rôles que le coupe-circuit prive de Bedrock et de l'appel du Runtime à 100 % du budget. |
| <a name="output_reset_command"></a> [reset\_command](#output\_reset\_command) | Remise en état après déclenchement : remonter d'abord la limite, PUIS réinitialiser (ADR-0054). |
<!-- END_TF_DOCS -->
