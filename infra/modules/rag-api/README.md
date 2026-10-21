# Module `rag-api`

La Lambda de l'agent RAG (image de conteneur), son **rôle IAM au plus juste**, son groupe de journaux et
sa **Function URL** en authentification IAM (ADR-0024, ADR-0047). Réutilisable : ne connaît ni
l'environnement ni le compte.

Droits du rôle, et rien d'autre :

| Droit | Ressource |
|---|---|
| `logs:CreateLogStream`, `logs:PutLogEvents` | son propre groupe de journaux |
| `bedrock:InvokeModel` | les profils d'inférence fournis |
| `bedrock:InvokeModel` | les modèles derrière ces profils, **seulement via ces profils** (`bedrock:InferenceProfileArn`) |
| `s3vectors:QueryVectors`, `s3vectors:GetVectors` | l'index de vecteurs fourni |

```hcl
module "api" {
  source                         = "../../../modules/rag-api"
  function_name                  = "rag-dev-api"
  image_uri                      = "123456789012.dkr.ecr.eu-west-3.amazonaws.com/rag-api@sha256:…"
  bedrock_inference_profile_arns = ["arn:aws:bedrock:eu-west-3:123456789012:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0"]
  bedrock_foundation_model_arns  = ["arn:aws:bedrock:eu-*::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0"]
  vector_index_arn               = "arn:aws:s3vectors:eu-west-3:123456789012:bucket/rag-dev-vectors/index/constitution-articles"
  reserved_concurrency           = null # ADR-0043 : en attente du quota
}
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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.69.1 |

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
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.assume](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |
| [aws_iam_policy_document.permissions](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_alias_name"></a> [alias\_name](#input\_alias\_name) | Alias servi par la Function URL (ADR-0065). | `string` | `"live"` | no |
| <a name="input_architecture"></a> [architecture](#input\_architecture) | Architecture du processeur (ADR-0045 : arm64, Graviton). | `string` | `"arm64"` | no |
| <a name="input_bedrock_foundation_model_arns"></a> [bedrock\_foundation\_model\_arns](#input\_bedrock\_foundation\_model\_arns) | Modèles de fondation derrière ces profils, motifs de région inclus (ex. arn:aws:bedrock:eu-*::foundation-model/…). | `list(string)` | n/a | yes |
| <a name="input_bedrock_inference_profile_arns"></a> [bedrock\_inference\_profile\_arns](#input\_bedrock\_inference\_profile\_arns) | Profils d'inférence Bedrock que la fonction peut appeler (ex. eu.anthropic.claude-haiku-4-5…). | `list(string)` | n/a | yes |
| <a name="input_environment_variables"></a> [environment\_variables](#input\_environment\_variables) | Variables d'environnement de la fonction (configuration RAG\_*, ADR-0034). Aucun secret : elles sont lisibles dans la console. | `map(string)` | `{}` | no |
| <a name="input_function_name"></a> [function\_name](#input\_function\_name) | Nom de la fonction Lambda (aussi nom du rôle IAM et du groupe de journaux). | `string` | n/a | yes |
| <a name="input_image_uri"></a> [image\_uri](#input\_image\_uri) | Image de conteneur, désignée par EMPREINTE (<dépôt>@sha256:…) : ce qui est déployé ne peut pas changer. | `string` | n/a | yes |
| <a name="input_log_retention_days"></a> [log\_retention\_days](#input\_log\_retention\_days) | Conservation des journaux, en jours. | `number` | `30` | no |
| <a name="input_memory_size"></a> [memory\_size](#input\_memory\_size) | Mémoire en Mo ; la puissance de calcul allouée est proportionnelle. | `number` | `1024` | no |
| <a name="input_permissions_boundary_arn"></a> [permissions\_boundary\_arn](#input\_permissions\_boundary\_arn) | Limite de permissions du rôle d'exécution (null : aucune). La CI refuse de gérer un rôle du projet sans elle (ADR-0060). | `string` | `null` | no |
| <a name="input_readable_ssm_parameter_arns"></a> [readable\_ssm\_parameter\_arns](#input\_readable\_ssm\_parameter\_arns) | Paramètres SSM (ex. clés LangFuse en SecureString) que la fonction peut lire au démarrage. Vide = aucun. | `list(string)` | `[]` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions simultanées réservées ET plafond (défense en profondeur, couche 3). null = pas de réservation (ADR-0043). | `number` | `null` | no |
| <a name="input_timeout"></a> [timeout](#input\_timeout) | Durée maximale d'une invocation, en secondes (CloudFront attend l'origine 30 s par défaut). | `number` | `30` | no |
| <a name="input_vector_index_arn"></a> [vector\_index\_arn](#input\_vector\_index\_arn) | ARN de l'index S3 Vectors interrogé par la fonction (lecture seule). | `string` | n/a | yes |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_alias_name"></a> [alias\_name](#output\_alias\_name) | Alias servi par la Function URL ; la CI le déplace vers la version évaluée. |
| <a name="output_function_arn"></a> [function\_arn](#output\_function\_arn) | ARN de la fonction (autorisation d'invocation par CloudFront en P4). |
| <a name="output_function_name"></a> [function\_name](#output\_function\_name) | Nom de la fonction. |
| <a name="output_function_url"></a> [function\_url](#output\_function\_url) | Adresse de la Function URL (appel signé SigV4 obligatoire). |
| <a name="output_log_group_name"></a> [log\_group\_name](#output\_log\_group\_name) | Groupe de journaux CloudWatch de la fonction. |
| <a name="output_published_version"></a> [published\_version](#output\_published\_version) | Dernière version publiée (candidate, pas forcément servie). |
| <a name="output_role_arn"></a> [role\_arn](#output\_role\_arn) | ARN du rôle d'exécution. |
| <a name="output_role_name"></a> [role\_name](#output\_role\_name) | Nom du rôle d'exécution (cible du coupe-circuit budgétaire en P5). |
<!-- END_TF_DOCS -->
