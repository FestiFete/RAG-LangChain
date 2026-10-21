# `layers/data`

Module de couche `data` : la base vectorielle de l'environnement et son contrat. Appelé par les racines `infra/envs/<env>/…` (ADR-0063), qui ne fournissent que des valeurs.

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.69 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_contract"></a> [contract](#module\_contract) | ../../modules/contract-publish | n/a |
| <a name="module_vector_store"></a> [vector\_store](#module\_vector\_store) | ../../modules/vector-store | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_embedding_dimension"></a> [embedding\_dimension](#input\_embedding\_dimension) | Dimension produite par le modèle d'embedding (Cohere Embed v4 : 1536). | `number` | `1536` | no |
| <a name="input_embedding_model"></a> [embedding\_model](#input\_embedding\_model) | Modèle d'embedding pour lequel l'index est construit (ADR-0037). | `string` | `"eu.cohere.embed-v4:0"` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_vector_bucket_name"></a> [vector\_bucket\_name](#output\_vector\_bucket\_name) | Nom du bucket de vecteurs. |
| <a name="output_vector_index_name"></a> [vector\_index\_name](#output\_vector\_index\_name) | Nom de l'index. |
<!-- END_TF_DOCS -->
