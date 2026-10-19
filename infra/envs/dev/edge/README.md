# Couche `dev/edge`

La façade publique de l'environnement **dev** (module [`frontend`](../../../modules/frontend/README.md)) :
CloudFront, bucket privé de la page (`web/`), OAC vers S3 et vers la Function URL lue dans le contrat
`/rag/dev/api/*`. Publie `/rag/dev/edge/*`.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/edge init
terraform -chdir=infra/envs/dev/edge plan -out=edge.tfplan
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
| <a name="module_frontend"></a> [frontend](#module\_frontend) | ../../../modules/frontend | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ssm_parameter.contract](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssm_parameter) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_ssm_parameter.api](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/ssm_parameter) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). | `string` | `"dev"` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). CloudFront est mondial ; le bucket et la Lambda sont dans cette région. | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_demo_url"></a> [demo\_url](#output\_demo\_url) | Adresse publique de la démo. |
<!-- END_TF_DOCS -->
