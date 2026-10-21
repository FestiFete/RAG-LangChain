# Bootstrap : le bucket S3 qui stockera l'état Terraform de toutes les couches (ADR-0027).
# Créé une seule fois, avec un état local, puis son propre état est migré dans ce bucket.

data "aws_caller_identity" "current" {}

locals {
  # Un nom de bucket est unique au monde : le numéro de compte et la région le garantissent.
  bucket_name = "${var.project}-tfstate-${data.aws_caller_identity.current.account_id}-${var.region}"
}

resource "aws_s3_bucket" "state" {
  bucket = local.bucket_name

  # Risques acceptés par conception (journal §27) :
  # checkov:skip=CKV_AWS_18:Pas de journaux d'accès S3 : bucket mono-utilisateur, CloudTrail trace déjà les appels d'API.
  # checkov:skip=CKV_AWS_144:Pas de réplication inter-régions : le versionnage suffit pour une démo.
  # checkov:skip=CKV_AWS_145:SSE-S3 plutôt que KMS : l'état ne contient aucun secret (règle du projet), ~1 $/mois évité.
  # checkov:skip=CKV2_AWS_62:Aucun traitement à déclencher à l'écriture de l'état ; pas de notification d'événements.

  lifecycle {
    prevent_destroy = true # un `terraform destroy` accidentel ne doit pas effacer l'état de tout le projet
  }
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled" # chaque écriture de l'état crée une version : on peut revenir en arrière
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256" # SSE-S3
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    object_ownership = "BucketOwnerEnforced" # ACL désactivées : seules les politiques IAM comptent
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "state" {
  bucket = aws_s3_bucket.state.id

  rule {
    id     = "expirer-anciennes-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = var.noncurrent_version_retention_days
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  depends_on = [aws_s3_bucket_versioning.state]
}

# HTTPS obligatoire : toute requête en clair est refusée.
data "aws_iam_policy_document" "state" {
  statement {
    sid       = "RefuserTransportNonChiffre"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"]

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

resource "aws_s3_bucket_policy" "state" {
  bucket = aws_s3_bucket.state.id
  policy = data.aws_iam_policy_document.state.json

  depends_on = [aws_s3_bucket_public_access_block.state]
}
