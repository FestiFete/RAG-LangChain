# Module « frontend » : la façade publique (ADR-0024, ADR-0050). Une distribution CloudFront, deux origines
# privées : le bucket de la page (OAC S3) et la Function URL de l'API (OAC Lambda). Rien n'est joignable
# autrement que par CloudFront. Il ne connaît ni l'environnement ni le compte.

locals {
  s3_origin_id     = "site"
  api_origin_id    = "api"
  api_origin_host  = trimsuffix(trimprefix(var.api_function_url, "https://"), "/")
  site_files       = fileset(var.site_dir, "**")
  content_types    = { html = "text/html; charset=utf-8", js = "text/javascript; charset=utf-8", css = "text/css; charset=utf-8", svg = "image/svg+xml", png = "image/png", ico = "image/x-icon", txt = "text/plain; charset=utf-8" }
  default_ctype    = "application/octet-stream"
  allowed_api_verb = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"] # CloudFront : tout ou GET/HEAD(/OPTIONS)
}

# Politiques gérées par AWS, retrouvées par leur nom (plutôt que des identifiants opaques écrits en dur).
data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "all_except_host" {
  name = "Managed-AllViewerExceptHostHeader"
}

# --- Bucket privé de la page --------------------------------------------------------------------------
resource "aws_s3_bucket" "site" {
  bucket = var.bucket_name

  # Risques acceptés par conception (journal §37) :
  # - pas de journaux d'accès S3 : seul CloudFront lit le bucket ;
  # - pas de versionnage ni de réplication : Git (web/) est la source de vérité, le contenu se reconstruit ;
  # - SSE-S3 plutôt que KMS : page publique ; SSE-KMS imposerait une politique de clé pour CloudFront.
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "site" {
  bucket = aws_s3_bucket.site.id
  rule {
    object_ownership = "BucketOwnerEnforced" # ACL désactivées : seule la politique du bucket compte
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "site" {
  bucket = aws_s3_bucket.site.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

# Seule CETTE distribution peut lire les fichiers (OAC + aws:SourceArn), et uniquement en HTTPS.
data "aws_iam_policy_document" "site" {
  statement {
    sid       = "AllowCloudFrontReadOnly"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.this.arn]
    }
  }

  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.site.arn, "${aws_s3_bucket.site.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "site" {
  bucket = aws_s3_bucket.site.id
  policy = data.aws_iam_policy_document.site.json

  depends_on = [aws_s3_bucket_public_access_block.site]
}

# Les fichiers de la page, depuis le dépôt : une modification de web/ apparaît dans le plan (etag = MD5).
resource "aws_s3_object" "site" {
  for_each = local.site_files

  bucket       = aws_s3_bucket.site.id
  key          = each.value
  source       = "${var.site_dir}/${each.value}"
  etag         = filemd5("${var.site_dir}/${each.value}")
  content_type = lookup(local.content_types, reverse(split(".", each.value))[0], local.default_ctype)
}

# --- Contrôles d'accès à l'origine (OAC) : CloudFront SIGNE ses requêtes (SigV4) -------------------------
resource "aws_cloudfront_origin_access_control" "site" {
  name                              = "${var.name}-s3"
  description                       = "CloudFront → bucket de la page"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_origin_access_control" "api" {
  name                              = "${var.name}-lambda"
  description                       = "CloudFront → Function URL de l'API"
  origin_access_control_origin_type = "lambda"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# --- Politiques de cache et d'en-têtes --------------------------------------------------------------------
resource "aws_cloudfront_cache_policy" "site" {
  name        = "${var.name}-site"
  comment     = "Page statique : cache court, une nouvelle version visible en quelques minutes"
  min_ttl     = 0
  default_ttl = var.site_default_ttl
  max_ttl     = 3600

  parameters_in_cache_key_and_forwarded_to_origin {
    enable_accept_encoding_brotli = true
    enable_accept_encoding_gzip   = true
    cookies_config {
      cookie_behavior = "none"
    }
    headers_config {
      header_behavior = "none"
    }
    query_strings_config {
      query_string_behavior = "none"
    }
  }
}

# En-têtes de sécurité ajoutés à TOUTES les réponses (page et API).
resource "aws_cloudfront_response_headers_policy" "security" {
  name    = "${var.name}-security"
  comment = "CSP stricte, HSTS, anti-cadre, anti-détection de type"

  security_headers_config {
    content_security_policy {
      # Rien n'est autorisé par défaut ; scripts, styles et appels réseau : uniquement ce site.
      content_security_policy = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
      override                = true
    }
    # checkov:skip=CKV_AWS_259:Pas de « preload » : le préchargement HSTS inscrit SON domaine dans les navigateurs ; *.cloudfront.net appartient à AWS (ADR-0032).
    strict_transport_security {
      access_control_max_age_sec = 63072000 # 2 ans : le navigateur n'essaiera plus jamais en HTTP
      include_subdomains         = true
      override                   = true
    }
    frame_options {
      frame_option = "DENY"
      override     = true
    }
    content_type_options {
      override = true
    }
    referrer_policy {
      referrer_policy = "strict-origin-when-cross-origin"
      override        = true
    }
  }
}

# --- Distribution -----------------------------------------------------------------------------------------
resource "aws_cloudfront_distribution" "this" {
  enabled             = true
  comment             = "${var.name} : page + API (/api/*)"
  default_root_object = "index.html"
  http_version        = "http2and3"
  is_ipv6_enabled     = true
  price_class         = var.price_class
  web_acl_id          = var.web_acl_arn

  origin {
    origin_id                = local.s3_origin_id
    domain_name              = aws_s3_bucket.site.bucket_regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.site.id
  }

  origin {
    origin_id                = local.api_origin_id
    domain_name              = local.api_origin_host
    origin_access_control_id = aws_cloudfront_origin_access_control.api.id

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 30 # = timeout de la Lambda
    }
  }

  # Par défaut : la page (bucket), en cache.
  default_cache_behavior {
    target_origin_id           = local.s3_origin_id
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = aws_cloudfront_cache_policy.site.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
  }

  # /api/* : la Lambda, jamais en cache. Tous les en-têtes du visiteur SAUF Host (la Function URL n'accepte que
  # son propre nom d'hôte), dont x-amz-content-sha256 que CloudFront intègre à sa signature.
  ordered_cache_behavior {
    path_pattern               = var.api_path_pattern
    target_origin_id           = local.api_origin_id
    viewer_protocol_policy     = "https-only"
    allowed_methods            = local.allowed_api_verb
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.all_except_host.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true # adresse *.cloudfront.net (ADR-0032)
  }

  # checkov:skip=CKV_AWS_86:Journaux d'accès CloudFront non activés à ce stade (coût, données personnelles : IP) ; métriques CloudWatch en P5.
  # checkov:skip=CKV_AWS_310:Pas de bascule d'origine : une seule région, démo sans engagement de disponibilité.
  # checkov:skip=CKV_AWS_374:Pas de restriction géographique : démo publique.
  # checkov:skip=CKV_AWS_174:Certificat par défaut *.cloudfront.net : la version TLS minimale n'est pas réglable sans domaine propre (ADR-0032).
}

# --- La Function URL n'accepte QUE cette distribution ---------------------------------------------------
# Deux autorisations exigées par Lambda pour l'OAC, chacune limitée à CETTE distribution (aws:SourceArn).
resource "aws_lambda_permission" "invoke_url" {
  statement_id           = "AllowCloudFrontInvokeFunctionUrl"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = var.api_function_name
  principal              = "cloudfront.amazonaws.com"
  source_arn             = aws_cloudfront_distribution.this.arn
  function_url_auth_type = "AWS_IAM"
}

resource "aws_lambda_permission" "invoke" {
  statement_id             = "AllowCloudFrontInvokeFunctionViaUrl"
  action                   = "lambda:InvokeFunction"
  function_name            = var.api_function_name
  principal                = "cloudfront.amazonaws.com"
  source_arn               = aws_cloudfront_distribution.this.arn
  invoked_via_function_url = true # uniquement à travers la Function URL, pas en appel direct
}
