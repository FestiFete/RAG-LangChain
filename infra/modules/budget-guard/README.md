# Module `budget-guard`

Budget mensuel du compte et **coupe-circuit budgétaire** (ADR-0026 couche 6, ADR-0054).

| Seuil (dépense du mois) | Effet |
|---|---|
| 50 %, 80 % (réel) | e-mail (SNS) |
| 100 % (prévision) | e-mail (SNS) |
| `circuit_breaker_threshold_percent` (réel) | **AWS Budgets attache `<name>-deny-bedrock` aux rôles protégés** : Bedrock refusé |

AWS Budgets endosse un rôle dédié dont l'unique droit est d'attacher **cette** politique à **ces** rôles.
Les données de coût de Budgets sont mises à jour plusieurs fois par jour : le coupe-circuit est le dernier
rempart, pas le premier (l'alarme de coût estimé du module `observability` réagit en minutes).

**Rétablir le service** après déclenchement (une fois la cause traitée) :

```bash
aws budgets execute-budget-action --account-id <compte> --budget-name <name>-monthly \
  --action-id <action_id> --execution-type RESET_BUDGET_ACTION
```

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
| [aws_budgets_budget.monthly](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/budgets_budget) | resource |
| [aws_budgets_budget_action.deny_bedrock](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/budgets_budget_action) | resource |
| [aws_iam_policy.deny_bedrock](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_policy) | resource |
| [aws_iam_role.budgets_action](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.budgets_action](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.budgets_action](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.budgets_assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.deny_bedrock](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_partition.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/partition) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_alert_thresholds_percent"></a> [alert\_thresholds\_percent](#input\_alert\_thresholds\_percent) | Seuils d'alerte sur la dépense RÉELLE, en % du budget (e-mails, sans action). | `list(number)` | <pre>[<br/>  50,<br/>  80<br/>]</pre> | no |
| <a name="input_alerts_topic_arn"></a> [alerts\_topic\_arn](#input\_alerts\_topic\_arn) | Sujet SNS qui reçoit les alertes du budget et la notification d'exécution de l'action. | `string` | n/a | yes |
| <a name="input_circuit_breaker_threshold_percent"></a> [circuit\_breaker\_threshold\_percent](#input\_circuit\_breaker\_threshold\_percent) | Seuil (% du budget, dépense réelle) au-delà duquel Bedrock est coupé pour les rôles protégés. | `number` | `100` | no |
| <a name="input_monthly_limit_usd"></a> [monthly\_limit\_usd](#input\_monthly\_limit\_usd) | Budget mensuel du compte, en dollars (ADR-0021 : démo à moins de 20-30 € par mois). | `number` | `20` | no |
| <a name="input_name"></a> [name](#input\_name) | Préfixe des noms (budget, politique, rôle d'exécution), ex. rag-dev. | `string` | n/a | yes |
| <a name="input_protected_role_names"></a> [protected\_role\_names](#input\_protected\_role\_names) | Rôles IAM auxquels la politique de refus de Bedrock est attachée quand le seuil est franchi. | `list(string)` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_action_id"></a> [action\_id](#output\_action\_id) | Identifiant de l'action de coupe-circuit (réinitialisation : aws budgets execute-budget-action). |
| <a name="output_budget_name"></a> [budget\_name](#output\_budget\_name) | Nom du budget mensuel. |
| <a name="output_deny_policy_arn"></a> [deny\_policy\_arn](#output\_deny\_policy\_arn) | Politique de refus de Bedrock (attachée aux rôles protégés au-delà du seuil). |
<!-- END_TF_DOCS -->
