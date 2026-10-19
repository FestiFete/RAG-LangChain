# Couche `shared`

Ressources **communes à tous les environnements** : le dépôt d'images ECR (module
[`container-registry`](../modules/container-registry/README.md)). Une image est construite **une fois**,
testée en dev, puis **promue** telle quelle en prod (même empreinte). Contrat publié dans SSM Parameter Store
(`/rag/shared/container-registry/*`).

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/shared init
terraform -chdir=infra/shared plan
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
| <a name="module_registry"></a> [registry](#module\_registry) | ../modules/container-registry | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.contract](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_max_image_count"></a> [max\_image\_count](#input\_max\_image\_count) | Nombre d'images conservées dans le dépôt. | `number` | `10` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet (préfixe des noms et des chemins SSM). | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_repository_url"></a> [repository\_url](#output\_repository\_url) | Adresse du dépôt : cible de `docker push`. |
<!-- END_TF_DOCS -->
