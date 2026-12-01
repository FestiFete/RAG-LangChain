# prompt-guardrail

Un guardrail Bedrock réduit au filtre d'attaques de prompt (`PROMPT_ATTACK`), et sa version publiée : le BFF
l'applique à la question du visiteur (`ApplyGuardrail`, source `INPUT`), en mode détection ou blocage
(C2, ADR-0096).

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
| [aws_bedrock_guardrail.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrock_guardrail) | resource |
| [aws_bedrock_guardrail_version.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/bedrock_guardrail_version) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_region.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/region) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_mode"></a> [mode](#input\_mode) | detect : signaler sans bloquer ; block : bloquer la question. | `string` | `"detect"` | no |
| <a name="input_name"></a> [name](#input\_name) | Nom du guardrail. | `string` | n/a | yes |
| <a name="input_profile_destination_regions"></a> [profile\_destination\_regions](#input\_profile\_destination\_regions) | Régions de destination du profil depuis la région source (documentation AWS, « Supported Regions for cross-Region guardrail inference »). | `list(string)` | <pre>[<br/>  "eu-central-1",<br/>  "eu-west-1",<br/>  "eu-west-3",<br/>  "eu-north-1"<br/>]</pre> | no |
| <a name="input_profile_id"></a> [profile\_id](#input\_profile\_id) | Profil inter-régions du niveau STANDARD. | `string` | `"eu.guardrail.v1:0"` | no |
| <a name="input_strength"></a> [strength](#input\_strength) | Sensibilité du filtre : LOW, MEDIUM ou HIGH (plus haut : plus de détections, plus de faux positifs). | `string` | `"HIGH"` | no |
| <a name="input_tier"></a> [tier](#input\_tier) | Niveau du filtre : CLASSIC (anglais, français, espagnol ; sans profil) ou STANDARD (60+ langues ; profil inter-régions). | `string` | `"STANDARD"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_apply_resource_arns"></a> [apply\_resource\_arns](#output\_apply\_resource\_arns) | Ressources de bedrock:ApplyGuardrail : le guardrail et, en STANDARD, le profil dans chaque région de destination. |
| <a name="output_arn"></a> [arn](#output\_arn) | ARN du guardrail. |
| <a name="output_id"></a> [id](#output\_id) | Identifiant du guardrail (RAG\_GUARDRAIL\_ID du BFF). |
| <a name="output_mode"></a> [mode](#output\_mode) | Mode du filtre (RAG\_GUARDRAIL\_MODE du BFF). |
| <a name="output_version"></a> [version](#output\_version) | Version publiée appelée par le BFF (RAG\_GUARDRAIL\_VERSION). |
<!-- END_TF_DOCS -->
