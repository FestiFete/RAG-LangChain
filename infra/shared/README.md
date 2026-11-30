# Couche `shared`

Ressources **communes à tous les environnements** : le dépôt d'images ECR (module
[`container-registry`](../modules/container-registry/README.md)) et l'accès de GitHub Actions par OIDC (module
[`github-oidc`](../modules/github-oidc/README.md), contrat `/rag/shared/ci/*`). Une image est construite **une fois**,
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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_agent_registry"></a> [agent\_registry](#module\_agent\_registry) | ../modules/container-registry | n/a |
| <a name="module_agent_registry_contract"></a> [agent\_registry\_contract](#module\_agent\_registry\_contract) | ../modules/contract-publish | n/a |
| <a name="module_ci_contract"></a> [ci\_contract](#module\_ci\_contract) | ../modules/contract-publish | n/a |
| <a name="module_github_oidc"></a> [github\_oidc](#module\_github\_oidc) | ../modules/github-oidc | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.workload_boundary](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_environments"></a> [environments](#input\_environments) | Environnements dont la CI gère les rôles, et dont le Runtime et les outils peuvent appeler Bedrock (mêmes environnements que la couche account). | `list(string)` | <pre>[<br/>  "dev",<br/>  "prod"<br/>]</pre> | no |
| <a name="input_github_repository"></a> [github\_repository](#input\_github\_repository) | Dépôt GitHub autorisé à utiliser les rôles de la CI (ADR-0056). | `string` | `"FestiFete/RAG-LangChain"` | no |
| <a name="input_github_repository_ids"></a> [github\_repository\_ids](#input\_github\_repository\_ids) | Identifiants numériques de FestiFete et de RAG-LangChain (sujet OIDC immuable, ADR-0057). | <pre>object({<br/>    owner      = number<br/>    repository = number<br/>  })</pre> | <pre>{<br/>  "owner": 1170742,<br/>  "repository": 1425609029<br/>}</pre> | no |
| <a name="input_max_image_count"></a> [max\_image\_count](#input\_max\_image\_count) | Nombre d'images conservées dans le dépôt. | `number` | `10` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet (préfixe des noms et des chemins SSM). | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_ci_deploy_role_arn"></a> [ci\_deploy\_role\_arn](#output\_ci\_deploy\_role\_arn) | Rôle de déploiement (workflow). |
| <a name="output_ci_plan_role_arn"></a> [ci\_plan\_role\_arn](#output\_ci\_plan\_role\_arn) | Rôle des pull requests (workflow). |
| <a name="output_contract_parameters"></a> [contract\_parameters](#output\_contract\_parameters) | Paramètres SSM publiés pour les autres couches. |
| <a name="output_repository_url"></a> [repository\_url](#output\_repository\_url) | Adresse du dépôt de l'agent : cible de `docker push` (scripts/push-image.sh). |
<!-- END_TF_DOCS -->
