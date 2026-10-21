# Bootstrap — bucket d'état Terraform

Crée le bucket S3 qui stocke l'état de **toutes** les couches Terraform du projet (ADR-0027, ADR-0041).
Appliqué **une seule fois**, avec un état local, puis son propre état a été migré dans ce bucket.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/bootstrap init
terraform -chdir=infra/bootstrap plan      # doit afficher « No changes »
```

Protections : accès public bloqué, chiffrement SSE-S3, versionnage (anciennes versions conservées 90 jours),
HTTPS obligatoire, ACL désactivées, `prevent_destroy`. Verrouillage de l'état : natif S3 (`use_lockfile`).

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

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_s3_bucket.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket) | resource |
| [aws_s3_bucket_lifecycle_configuration.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_lifecycle_configuration) | resource |
| [aws_s3_bucket_ownership_controls.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_ownership_controls) | resource |
| [aws_s3_bucket_policy.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_policy) | resource |
| [aws_s3_bucket_public_access_block.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_public_access_block) | resource |
| [aws_s3_bucket_server_side_encryption_configuration.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_server_side_encryption_configuration) | resource |
| [aws_s3_bucket_versioning.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_versioning) | resource |
| [aws_caller_identity.current](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/caller_identity) | data source |
| [aws_iam_policy_document.state](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_noncurrent_version_retention_days"></a> [noncurrent\_version\_retention\_days](#input\_noncurrent\_version\_retention\_days) | Durée de conservation des anciennes versions de l'état (récupération après erreur). | `number` | `90` | no |
| <a name="input_project"></a> [project](#input\_project) | Nom court du projet, utilisé dans les noms et les étiquettes. | `string` | `"rag"` | no |
| <a name="input_region"></a> [region](#input\_region) | Région AWS du bucket d'état (ADR-0030). | `string` | `"eu-west-3"` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_region"></a> [region](#output\_region) | Région du bucket d'état. |
| <a name="output_state_bucket"></a> [state\_bucket](#output\_state\_bucket) | Bucket S3 qui stocke l'état Terraform (à utiliser dans le bloc backend de chaque couche). |
<!-- END_TF_DOCS -->
