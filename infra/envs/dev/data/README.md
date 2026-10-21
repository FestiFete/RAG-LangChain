# Couche `dev/data`

Base vectorielle de l'environnement **dev** (module [`vector-store`](../../../modules/vector-store/README.md))
et **contrat** publié dans SSM Parameter Store (`/rag/dev/vector-store/*`) pour la couche `app`.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/data init
terraform -chdir=infra/envs/dev/data plan
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.69.1 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_vector_store"></a> [vector\_store](#module\_vector\_store) | ../../../modules/vector-store | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.contract](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_embedding_dimension"></a> [embedding\_dimension](#input\_embedding\_dimension) | Dimension produite par le modèle d'embedding (Cohere Embed v4 : 1536). | `number` | `1536` | no |
| <a name="input_embedding_model"></a> [embedding\_model](#input\_embedding\_model) | Modèle d'embedding pour lequel l'index est construit (ADR-0037). | `string` | `"eu.cohere.embed-v4:0"` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_vector_bucket_name"></a> [vector\_bucket\_name](#output\_vector\_bucket\_name) | Nom du bucket de vecteurs. |
| <a name="output_vector_index_name"></a> [vector\_index\_name](#output\_vector\_index\_name) | Nom de l'index. |
<!-- END_TF_DOCS -->
