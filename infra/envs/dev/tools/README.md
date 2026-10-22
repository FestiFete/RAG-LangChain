# Couche `dev/tools`

La Lambda des **outils de l'agent** pour l'environnement **dev** (module [`rag-tools`](../../../modules/rag-tools/README.md)) :
`get_article` (lecture par clé, sans Bedrock) et `search_constitution` (embedding puis recherche), sur l'index
publié par `dev/data` (`/rag/dev/vector-store/*`). Publie son contrat pour la Gateway AgentCore (P8.2) :
`/rag/dev/tools/*`. Aucune entrée publique.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/tools init
terraform -chdir=infra/envs/dev/tools plan -out=tools.tfplan
uv run python scripts/call_tool.py dev get_article '{"number": "49"}'
```

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.10.0, < 2.0.0 |
| <a name="requirement_archive"></a> [archive](#requirement\_archive) | ~> 2.8 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | ~> 6.69 |

## Providers

No providers.

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_layer"></a> [layer](#module\_layer) | ../../../layers/tools | n/a |

## Resources

No resources.

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environment"></a> [environment](#input\_environment) | Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062). | `string` | n/a | yes |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |
| <a name="input_reserved_concurrency"></a> [reserved\_concurrency](#input\_reserved\_concurrency) | Exécutions réservées et plafonnées de la Lambda d'outils. | `number` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Voir le module de couche infra/layers/tools. |
| <a name="output_function_name"></a> [function\_name](#output\_function\_name) | Voir le module de couche infra/layers/tools. |
| <a name="output_package_sha256"></a> [package\_sha256](#output\_package\_sha256) | Voir le module de couche infra/layers/tools. |
<!-- END_TF_DOCS -->
