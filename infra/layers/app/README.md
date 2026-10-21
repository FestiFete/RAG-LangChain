# `layers/app`

Module de couche `app` : la Lambda de l'agent, configurée par les contrats de `data` et `shared`. Appelé par les racines `infra/envs/<env>/…` (ADR-0063), qui ne fournissent que des valeurs.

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

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_api"></a> [api](#module\_api) | ../../modules/rag-api | n/a |
| <a name="module_ci"></a> [ci](#module\_ci) | ../../modules/contract-read | n/a |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_registry"></a> [registry](#module\_registry) | ../../modules/contract-read | n/a |
| <a name="module_vector_store"></a> [vector\_store](#module\_vector\_store) | ../../modules/contract-read | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_ecr_image.api](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ecr_image) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_image_tag"></a> [image\_tag](#input\_image\_tag) | Étiquette de l'image à déployer (SHA du commit, ADR-0045). Résolue en empreinte avant le déploiement. | `string` | n/a | yes |
| <a name="input_langfuse_enabled"></a> [langfuse\_enabled](#input\_langfuse\_enabled) | Traçage LangFuse sans contenu (ADR-0055) ; les clés doivent exister dans SSM (scripts/put\_langfuse\_keys.py). | `bool` | `true` | no |
| <a name="input_llm_model"></a> [llm\_model](#input\_llm\_model) | Profil d'inférence du modèle de génération (ADR-0038). | `string` | `"eu.anthropic.claude-haiku-4-5-20251001-v1:0"` | no |
| <a name="input_memory_size"></a> [memory\_size](#input\_memory\_size) | Mémoire de la Lambda, en Mo. | `number` | `1024` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées (1 en dev, ADR-0026) ; null tant que le quota du compte est à 10 (ADR-0043). | `number` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_function_url"></a> [function\_url](#output\_function\_url) | Function URL (appel signé SigV4 obligatoire). |
| <a name="output_image_uri"></a> [image\_uri](#output\_image\_uri) | Image déployée, désignée par empreinte. |
<!-- END_TF_DOCS -->
