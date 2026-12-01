# Module `frontend`

La façade publique (ADR-0024, ADR-0050) : une distribution **CloudFront** devant deux origines **privées**.

| Chemin | Origine | Accès | Cache |
|---|---|---|---|
| `/*` | bucket S3 de la page | OAC S3 (`aws:SourceArn` = cette distribution) | `Managed-CachingOptimized` (invalider au déploiement) |
| `/api/*` | Function URL (`AWS_IAM`) | OAC Lambda + `InvokeFunctionUrl` / `InvokeFunction` limités à cette distribution | aucun |

Toutes les réponses reçoivent les en-têtes de `Managed-SecurityHeadersPolicy` (HSTS, `X-Frame-Options`,
`X-Content-Type-Options`, `Referrer-Policy`) ; la CSP est dans la page (balise `<meta>`), car le forfait
CloudFront gratuit n'accepte que des politiques gérées (ADR-0051). Les fichiers de `site_dir` sont envoyés dans le bucket par Terraform.

```hcl
module "frontend" {
  source            = "../../../modules/frontend"
  name              = "rag-dev-web"
  bucket_name       = "rag-dev-web-123456789012"
  site_dir          = "${path.root}/../../../../web"
  api_function_name = "rag-dev-api"
  api_function_url  = "https://abc123.lambda-url.eu-west-3.on.aws/"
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
| [aws_cloudfront_distribution.this](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudfront_distribution) | resource |
| [aws_cloudfront_origin_access_control.api](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudfront_origin_access_control) | resource |
| [aws_cloudfront_origin_access_control.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudfront_origin_access_control) | resource |
| [aws_lambda_permission.invoke](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_permission) | resource |
| [aws_lambda_permission.invoke_url](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/lambda_permission) | resource |
| [aws_s3_bucket.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket) | resource |
| [aws_s3_bucket_ownership_controls.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_ownership_controls) | resource |
| [aws_s3_bucket_policy.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_policy) | resource |
| [aws_s3_bucket_public_access_block.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_public_access_block) | resource |
| [aws_s3_bucket_server_side_encryption_configuration.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket_server_side_encryption_configuration) | resource |
| [aws_s3_object.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_object) | resource |
| [aws_cloudfront_cache_policy.disabled](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudfront_cache_policy) | data source |
| [aws_cloudfront_cache_policy.optimized](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudfront_cache_policy) | data source |
| [aws_cloudfront_origin_request_policy.all_except_host](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudfront_origin_request_policy) | data source |
| [aws_cloudfront_response_headers_policy.security](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudfront_response_headers_policy) | data source |
| [aws_iam_policy_document.site](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/iam_policy_document) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_api_function_alias"></a> [api\_function\_alias](#input\_api\_function\_alias) | Alias de la fonction servi par sa Function URL (ADR-0065) : les autorisations portent sur lui. | `string` | n/a | yes |
| <a name="input_api_function_name"></a> [api\_function\_name](#input\_api\_function\_name) | Nom de la fonction Lambda derrière /api/* (pour lui accorder l'invocation par CETTE distribution). | `string` | n/a | yes |
| <a name="input_api_function_url"></a> [api\_function\_url](#input\_api\_function\_url) | Function URL de l'API (https://<id>.lambda-url.<région>.on.aws/), en authentification AWS\_IAM. | `string` | n/a | yes |
| <a name="input_api_path_pattern"></a> [api\_path\_pattern](#input\_api\_path\_pattern) | Chemins routés vers l'API. | `string` | `"/api/*"` | no |
| <a name="input_bucket_name"></a> [bucket\_name](#input\_bucket\_name) | Nom du bucket privé qui contient la page (unique au monde). | `string` | n/a | yes |
| <a name="input_name"></a> [name](#input\_name) | Préfixe des noms (politiques CloudFront, OAC), ex. rag-dev-web. | `string` | n/a | yes |
| <a name="input_price_class"></a> [price\_class](#input\_price\_class) | Points de présence (PriceClass\_100 : Europe et Amérique du Nord ; PriceClass\_All exigé par les forfaits à prix fixe). | `string` | `"PriceClass_100"` | no |
| <a name="input_site_dir"></a> [site\_dir](#input\_site\_dir) | Dossier local des fichiers de la page (index.html, app.js, style.css…), envoyés dans le bucket. | `string` | n/a | yes |
| <a name="input_web_acl_arn"></a> [web\_acl\_arn](#input\_web\_acl\_arn) | ARN du WAF (portée CLOUDFRONT, us-east-1) associé à la distribution ; null = aucun (P4.3). | `string` | `null` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_bucket_name"></a> [bucket\_name](#output\_bucket\_name) | Bucket privé de la page. |
| <a name="output_distribution_arn"></a> [distribution\_arn](#output\_distribution\_arn) | ARN de la distribution. |
| <a name="output_distribution_domain"></a> [distribution\_domain](#output\_distribution\_domain) | Adresse publique de la démo (*.cloudfront.net). |
| <a name="output_distribution_id"></a> [distribution\_id](#output\_distribution\_id) | Identifiant de la distribution (invalidations, métriques). |
<!-- END_TF_DOCS -->
