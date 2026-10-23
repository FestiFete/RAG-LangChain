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

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/edge | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_api_component"></a> [api\_component](#input\_api\_component) | Contrat de la fonction derrière /api/* : api (ancienne Lambda) ou bff (P8.6c, ADR-0083). | `string` | `"api"` | no |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Voir le module de couche infra/layers/edge. |
| <a name="output_demo_url"></a> [demo\_url](#output\_demo\_url) | Voir le module de couche infra/layers/edge. |
| <a name="output_pricing_plan_status"></a> [pricing\_plan\_status](#output\_pricing\_plan\_status) | Voir le module de couche infra/layers/edge. |
| <a name="output_waf_capacity"></a> [waf\_capacity](#output\_waf\_capacity) | Voir le module de couche infra/layers/edge. |
<!-- END_TF_DOCS -->
