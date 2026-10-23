# Couche `dev/observability`

Métriques métier, alarmes, notifications et tableau de bord de l'environnement **dev** (module
[`observability`](../../../modules/observability/README.md)), à partir des contrats `/rag/dev/api/*` et
`/rag/dev/edge/*`. L'adresse des alertes est lue dans `/rag/shared/alert-email`, créé une fois hors de Terraform :

```bash
aws ssm put-parameter --name /rag/shared/alert-email --type String --value "adresse@exemple.fr"
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/observability init
terraform -chdir=infra/envs/dev/observability plan -out=obs.tfplan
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
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/observability | n/a |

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
| <a name="output_alarm_names"></a> [alarm\_names](#output\_alarm\_names) | Voir le module de couche infra/layers/observability. |
| <a name="output_dashboard_url"></a> [dashboard\_url](#output\_dashboard\_url) | Voir le module de couche infra/layers/observability. |
<!-- END_TF_DOCS -->
