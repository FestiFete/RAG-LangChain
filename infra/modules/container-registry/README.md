# Module `container-registry`

Dépôt **Amazon ECR** pour les images de conteneur de la Lambda (ADR-0044). Réutilisable : ne connaît ni
l'environnement ni le compte.

- étiquettes **non modifiables** (une étiquette = une image, pour toujours) ;
- **analyse de vulnérabilités** à chaque envoi ;
- chiffrement **KMS** avec la clé gérée par AWS (`aws/ecr`), non modifiable après création ;
- **cycle de vie** : images sans étiquette supprimées après 1 jour, au plus `max_image_count` images conservées ;
- **politique du dépôt** : seul le service Lambda, pour les fonctions désignées, peut télécharger les images.

```hcl
module "registry" {
  source                     = "../modules/container-registry"
  repository_name            = "rag-api"
  lambda_source_arn_patterns = ["arn:aws:lambda:eu-west-3:123456789012:function:rag-*"]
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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.71.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_ecr_lifecycle_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecr_lifecycle_policy) | resource |
| [aws_ecr_repository.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecr_repository) | resource |
| [aws_ecr_repository_policy.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecr_repository_policy) | resource |
| [aws_iam_policy_document.lambda_pull](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_force_delete"></a> [force\_delete](#input\_force\_delete) | Autoriser la suppression du dépôt même s'il contient des images (à réserver aux essais). | `bool` | `false` | no |
| <a name="input_lambda_source_arn_patterns"></a> [lambda\_source\_arn\_patterns](#input\_lambda\_source\_arn\_patterns) | Motifs d'ARN des fonctions Lambda autorisées à télécharger les images (ex. arn:aws:lambda:eu-west-3:123456789012:function:rag-*). Vide : pas de politique de dépôt (un Runtime AgentCore tire l'image avec son propre rôle, ADR-0080). | `list(string)` | `[]` | no |
| <a name="input_max_image_count"></a> [max\_image\_count](#input\_max\_image\_count) | Nombre d'images conservées ; les plus anciennes au-delà sont supprimées automatiquement. | `number` | `10` | no |
| <a name="input_repository_name"></a> [repository\_name](#input\_repository\_name) | Nom du dépôt d'images (unique dans le compte et la région). | `string` | n/a | yes |
| <a name="input_untagged_expiry_days"></a> [untagged\_expiry\_days](#input\_untagged\_expiry\_days) | Délai (jours) avant suppression des images sans étiquette (couches orphelines d'une construction). | `number` | `1` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_registry_id"></a> [registry\_id](#output\_registry\_id) | Identifiant du registre (numéro du compte). |
| <a name="output_repository_arn"></a> [repository\_arn](#output\_repository\_arn) | ARN du dépôt (pour les politiques IAM du déploiement). |
| <a name="output_repository_name"></a> [repository\_name](#output\_repository\_name) | Nom du dépôt. |
| <a name="output_repository_url"></a> [repository\_url](#output\_repository\_url) | Adresse du dépôt (<compte>.dkr.ecr.<région>.amazonaws.com/<nom>), cible de `docker push`. |
<!-- END_TF_DOCS -->
