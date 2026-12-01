# Module `observability`

Exploitation de la démo (ADR-0031, ADR-0053) : **métriques métier** tirées des journaux JSON (filtres de
métriques), **alarmes**, **notifications SNS** par e-mail et **tableau de bord** CloudWatch.

| Métrique (espace `RAG/<name>`) | Source |
|---|---|
| `Questions`, `Refusals`, `InternalErrors` | lignes `answered` / `refused = true` / `internal_error` |
| `InputTokens`, `OutputTokens` | champs `input_tokens`, `output_tokens` |

| Alarme | Seuil |
|---|---|
| `lambda-errors` | ≥ 1 erreur Lambda (timeout, mémoire, initialisation) en 5 min |
| `internal-errors` | ≥ 1 réponse 500 interceptée par le gestionnaire en 5 min |
| `lambda-throttles` | ≥ 1 requête refusée faute d'exécution disponible en 5 min |
| `lambda-duration-p95` | p95 > 2/3 du timeout, deux périodes de 5 min |
| `lambda-invocations-high` | > `hourly_invocations_threshold` invocations par heure |
| `bedrock-cost-daily` | coût Bedrock estimé (tokens × prix) > `daily_cost_threshold_usd` sur 24 h |

L'abonnement e-mail doit être **confirmé** par le lien reçu.

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_cloudwatch_dashboard.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_dashboard) | resource |
| [aws_cloudwatch_log_metric_filter.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_log_metric_filter) | resource |
| [aws_cloudwatch_metric_alarm.agentcore_errors](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.agentcore_sessions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.agentcore_throttles](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.cedar_denies](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.daily_cost](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.duration_p95](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.guardrail_unavailable](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.internal_errors](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.invocations](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.lambda_errors](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.memory_errors](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.prompt_attacks](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.throttles](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_cloudwatch_metric_alarm.upstream_unavailable](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudwatch_metric_alarm) | resource |
| [aws_sns_topic.alerts](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic) | resource |
| [aws_sns_topic_policy.alerts](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic_policy) | resource |
| [aws_sns_topic_subscription.email](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/sns_topic_subscription) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.alerts](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_agent_log_group_name"></a> [agent\_log\_group\_name](#input\_agent\_log\_group\_name) | Groupe de journaux JSON de l'agent s'il est séparé de la fonction (AgentCore Runtime, P8.8) : source des refus et des tokens. null : ceux de la fonction. | `string` | `null` | no |
| <a name="input_agentcore"></a> [agentcore](#input\_agentcore) | Ressources AgentCore surveillées (C1c, ADR-0095). null : aucune alarme AgentCore (environnement sans agent). | <pre>object({<br/>    runtime_arn         = string<br/>    runtime_metric_name = string # dimension « Name » des métriques du Runtime : <nom du runtime>::<endpoint><br/>    gateway_arn         = string<br/>    memory_arn          = string<br/>    policy_engine_id    = string<br/>  })</pre> | `null` | no |
| <a name="input_alert_email"></a> [alert\_email](#input\_alert\_email) | Adresse qui reçoit les alertes (l'abonnement doit être confirmé par le lien reçu). | `string` | n/a | yes |
| <a name="input_daily_cost_threshold_usd"></a> [daily\_cost\_threshold\_usd](#input\_daily\_cost\_threshold\_usd) | Seuil de l'alarme de coût Bedrock estimé, en dollars par jour. | `number` | `1` | no |
| <a name="input_distribution_id"></a> [distribution\_id](#input\_distribution\_id) | Distribution CloudFront (tableau de bord). | `string` | n/a | yes |
| <a name="input_function_name"></a> [function\_name](#input\_function\_name) | Fonction Lambda surveillée. | `string` | n/a | yes |
| <a name="input_function_timeout_seconds"></a> [function\_timeout\_seconds](#input\_function\_timeout\_seconds) | Timeout de la fonction : l'alarme de latence se déclenche avant de l'atteindre. | `number` | `30` | no |
| <a name="input_hourly_invocations_threshold"></a> [hourly\_invocations\_threshold](#input\_hourly\_invocations\_threshold) | Invocations par heure au-delà desquelles le trafic est jugé anormal. | `number` | `300` | no |
| <a name="input_log_group_name"></a> [log\_group\_name](#input\_log\_group\_name) | Groupe de journaux JSON de la fonction (source des métriques métier). | `string` | n/a | yes |
| <a name="input_name"></a> [name](#input\_name) | Préfixe des noms (sujet SNS, alarmes, tableau de bord, espace de métriques), ex. rag-dev. | `string` | n/a | yes |
| <a name="input_price_input_per_million_usd"></a> [price\_input\_per\_million\_usd](#input\_price\_input\_per\_million\_usd) | Prix Bedrock du modèle de génération, par million de tokens d'entrée (Haiku 4.5, eu-west-3 : 1,10 $). | `number` | `1.1` | no |
| <a name="input_price_output_per_million_usd"></a> [price\_output\_per\_million\_usd](#input\_price\_output\_per\_million\_usd) | Prix par million de tokens de sortie (Haiku 4.5, eu-west-3 : 5,50 $). | `number` | `5.5` | no |
| <a name="input_prompt_attacks_per_hour_threshold"></a> [prompt\_attacks\_per\_hour\_threshold](#input\_prompt\_attacks\_per\_hour\_threshold) | Questions détectées comme attaques de prompt en 1 h au-delà desquelles on alerte (au-dessus d'un passage du jeu adversarial). | `number` | `20` | no |
| <a name="input_region"></a> [region](#input\_region) | Région de la fonction (les métriques CloudFront et WAF sont en us-east-1). | `string` | n/a | yes |
| <a name="input_sessions_per_hour_threshold"></a> [sessions\_per\_hour\_threshold](#input\_sessions\_per\_hour\_threshold) | Sessions du Runtime par heure au-delà desquelles la dépense dérive (une microVM par session). | `number` | `100` | no |
| <a name="input_web_acl_name"></a> [web\_acl\_name](#input\_web\_acl\_name) | Web ACL WAF (tableau de bord). | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_alarm_names"></a> [alarm\_names](#output\_alarm\_names) | Alarmes créées. |
| <a name="output_alerts_topic_arn"></a> [alerts\_topic\_arn](#output\_alerts\_topic\_arn) | Sujet SNS des alertes (aussi utilisé par les budgets, P5.3). |
| <a name="output_dashboard_name"></a> [dashboard\_name](#output\_dashboard\_name) | Nom du tableau de bord CloudWatch. |
| <a name="output_metrics_namespace"></a> [metrics\_namespace](#output\_metrics\_namespace) | Espace des métriques métier tirées des journaux. |
<!-- END_TF_DOCS -->
