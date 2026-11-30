# agentcore-gateway

Une Gateway AgentCore (MCP, entrée SigV4) devant la Lambda d'outils, et son rôle de sortie (P8.2, ADR-0074).
Une politique de ressource refuse l'entrée à tout rôle hors de `allowed_invoker_arns` (P8.3, ADR-0075), et un moteur de
politiques Cedar décide de chaque appel d'outil (P8.4, ADR-0076 ; les politiques sont écrites par l'appelant du module).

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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.71.0 |
| <a name="provider_time"></a> [time](#provider\_time) | 0.14.2 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_bedrockagentcore_gateway.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_gateway) | resource |
| [aws_bedrockagentcore_gateway_target.tools](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_gateway_target) | resource |
| [aws_bedrockagentcore_policy_engine.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_policy_engine) | resource |
| [aws_bedrockagentcore_resource_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrockagentcore_resource_policy) | resource |
| [aws_iam_role.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role) | resource |
| [aws_iam_role_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [time_sleep.role_propagation](https://registry.terraform.io/providers/hashicorp/time/latest/docs/resources/sleep) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.permissions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.resource](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_region.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/region) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_allowed_invoker_arns"></a> [allowed\_invoker\_arns](#input\_allowed\_invoker\_arns) | ARN des SEULS rôles autorisés à appeler la Gateway (aws:PrincipalArn) ; ils peuvent ne pas exister encore. Tous les autres sont refusés, administrateur compris. | `list(string)` | n/a | yes |
| <a name="input_description"></a> [description](#input\_description) | Description de la Gateway. | `string` | `null` | no |
| <a name="input_instructions"></a> [instructions](#input\_instructions) | Instructions MCP renvoyées au client à l'initialisation : à quoi servent ces outils. | `string` | `null` | no |
| <a name="input_name"></a> [name](#input\_name) | Nom de la Gateway (aussi nom de son rôle IAM). | `string` | n/a | yes |
| <a name="input_permissions_boundary_arn"></a> [permissions\_boundary\_arn](#input\_permissions\_boundary\_arn) | Limite de permissions du rôle de la Gateway (ADR-0060). | `string` | n/a | yes |
| <a name="input_policy_engine_mode"></a> [policy\_engine\_mode](#input\_policy\_engine\_mode) | Mode du moteur de politiques : ENFORCE (les refus s'appliquent) ou LOG\_ONLY (tout passe, décisions mesurées). | `string` | `"ENFORCE"` | no |
| <a name="input_target_name"></a> [target\_name](#input\_target\_name) | Nom de la cible : préfixe des outils vus par le LLM (« <cible>\_\_\_<outil> »). | `string` | n/a | yes |
| <a name="input_tool_schemas"></a> [tool\_schemas](#input\_tool\_schemas) | Outils exposés (format MCP : name, description, inputSchema avec des propriétés de type chaîne). | <pre>list(object({<br/>    name        = string<br/>    description = string<br/>    inputSchema = object({<br/>      type       = string<br/>      properties = map(object({ type = string, description = string }))<br/>      required   = list(string)<br/>    })<br/>  }))</pre> | n/a | yes |
| <a name="input_tools_function_arn"></a> [tools\_function\_arn](#input\_tools\_function\_arn) | ARN de la Lambda d'outils : la seule fonction que le rôle de la Gateway peut invoquer. | `string` | n/a | yes |
| <a name="input_tools_function_name"></a> [tools\_function\_name](#input\_tools\_function\_name) | Nom de la Lambda d'outils (description de la cible). | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_gateway_arn"></a> [gateway\_arn](#output\_gateway\_arn) | ARN de la Gateway (ressource des politiques bedrock-agentcore:InvokeGateway). |
| <a name="output_gateway_id"></a> [gateway\_id](#output\_gateway\_id) | Identifiant de la Gateway. |
| <a name="output_gateway_url"></a> [gateway\_url](#output\_gateway\_url) | Point d'entrée MCP de la Gateway. |
| <a name="output_policy_engine_arn"></a> [policy\_engine\_arn](#output\_policy\_engine\_arn) | ARN du moteur de politiques. |
| <a name="output_policy_engine_id"></a> [policy\_engine\_id](#output\_policy\_engine\_id) | Identifiant du moteur de politiques (les politiques Cedar s'y rattachent). |
| <a name="output_role_name"></a> [role\_name](#output\_role\_name) | Nom du rôle de la Gateway. |
| <a name="output_target_id"></a> [target\_id](#output\_target\_id) | Identifiant de la cible des outils. |
| <a name="output_target_name"></a> [target\_name](#output\_target\_name) | Nom de la cible des outils (préfixe « <cible>\_\_\_<outil> », aussi dans les actions Cedar). |
<!-- END_TF_DOCS -->
