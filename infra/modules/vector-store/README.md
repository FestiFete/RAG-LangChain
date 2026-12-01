# Module `vector-store`

Bucket **Amazon S3 Vectors** et index de vecteurs (ADR-0023, ADR-0037). Réutilisable : ne connaît ni
l'environnement ni le compte. La **dimension** et la **métrique** ne sont pas modifiables après création :
les changer impose de recréer l'index et de ré-indexer le corpus.

```hcl
module "vector_store" {
  source                       = "../../../modules/vector-store"
  bucket_name                  = "rag-dev-vectors"
  index_name                   = "constitution-articles"
  dimension                    = 1536 # Cohere Embed v4
  non_filterable_metadata_keys = ["_page_content", "titre", "pages", "alineas", "source"]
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
| <a name="provider_aws"></a> [aws](#provider\_aws) | 6.74.0 |

## Modules

No modules.

## Resources

| Name | Type |
| ---- | ---- |
| [aws_s3vectors_index.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3vectors_index) | resource |
| [aws_s3vectors_vector_bucket.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3vectors_vector_bucket) | resource |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_bucket_name"></a> [bucket\_name](#input\_bucket\_name) | Nom du bucket de vecteurs (unique dans le compte et la région). | `string` | n/a | yes |
| <a name="input_dimension"></a> [dimension](#input\_dimension) | Dimension des vecteurs : doit correspondre EXACTEMENT au modèle d'embedding (non modifiable après création). | `number` | n/a | yes |
| <a name="input_distance_metric"></a> [distance\_metric](#input\_distance\_metric) | Métrique de distance (non modifiable après création). | `string` | `"cosine"` | no |
| <a name="input_force_destroy"></a> [force\_destroy](#input\_force\_destroy) | Autoriser la suppression du bucket même s'il contient des vecteurs (à réserver aux environnements jetables). | `bool` | `false` | no |
| <a name="input_index_name"></a> [index\_name](#input\_index\_name) | Nom de l'index de vecteurs. | `string` | n/a | yes |
| <a name="input_non_filterable_metadata_keys"></a> [non\_filterable\_metadata\_keys](#input\_non\_filterable\_metadata\_keys) | Métadonnées stockées mais non filtrables (texte du chunk, informations d'affichage). | `list(string)` | `[]` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_bucket_arn"></a> [bucket\_arn](#output\_bucket\_arn) | ARN du bucket de vecteurs. |
| <a name="output_bucket_name"></a> [bucket\_name](#output\_bucket\_name) | Nom du bucket de vecteurs. |
| <a name="output_dimension"></a> [dimension](#output\_dimension) | Dimension de l'index. |
| <a name="output_index_arn"></a> [index\_arn](#output\_index\_arn) | ARN de l'index (pour les politiques IAM de la couche app). |
| <a name="output_index_name"></a> [index\_name](#output\_index\_name) | Nom de l'index. |
<!-- END_TF_DOCS -->
