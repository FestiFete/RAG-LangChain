# Module « container-registry » : un dépôt Amazon ECR pour les images de la Lambda (ADR-0044) ou du Runtime (ADR-0080).
# Il ne connaît ni l'environnement ni le compte : tout lui est passé en paramètres.

resource "aws_ecr_repository" "this" {
  name         = var.repository_name
  force_delete = var.force_delete

  # Étiquettes NON modifiables : « a1b2c3d » désigne toujours la même image. Ce qui tourne en prod
  # est exactement ce qui a été testé en dev (on promeut une image, on ne la reconstruit pas).
  image_tag_mutability = "IMMUTABLE"

  # Analyse de vulnérabilités (CVE des paquets du système et de Python) à chaque envoi.
  image_scanning_configuration {
    scan_on_push = true
  }

  # Clé KMS gérée par AWS (aws/ecr) : pas de frais mensuels, chaque déchiffrement tracé dans CloudTrail.
  # Non modifiable après création (changer le chiffrement impose de recréer le dépôt).
  encryption_configuration {
    encryption_type = "KMS"
  }

  # Le dépôt porte toutes les images de retour arrière, de dev comme de prod : jamais détruit par Terraform.
  lifecycle {
    prevent_destroy = true
  }
}

# --- Cycle de vie : le registre ne grossit pas indéfiniment -----------------------------------------
# Les règles sont évaluées par priorité croissante ; une règle « any » doit avoir la priorité la plus basse.
resource "aws_ecr_lifecycle_policy" "this" {
  repository = aws_ecr_repository.this.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Images sans étiquette : supprimées après ${var.untagged_expiry_days} jour(s)"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = var.untagged_expiry_days
        }
        action = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "On garde les ${var.max_image_count} images les plus récentes"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = var.max_image_count
        }
        action = { type = "expire" }
      },
    ]
  })
}

# --- Politique du dépôt : seul le service Lambda, pour NOS fonctions, peut télécharger les images ----
# Sans cette déclaration, Lambda l'ajouterait lui-même au premier déploiement : Terraform verrait alors
# une dérive. La déclarer ici la rend explicite, relue et limitée aux fonctions du projet.
data "aws_iam_policy_document" "lambda_pull" {
  count = length(var.lambda_source_arn_patterns) > 0 ? 1 : 0

  statement {
    sid     = "LambdaECRImageRetrievalPolicy"
    effect  = "Allow"
    actions = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }

    condition {
      test     = "StringLike"
      variable = "aws:SourceArn"
      values   = var.lambda_source_arn_patterns
    }
  }
}

resource "aws_ecr_repository_policy" "this" {
  count = length(var.lambda_source_arn_patterns) > 0 ? 1 : 0

  repository = aws_ecr_repository.this.name
  policy     = data.aws_iam_policy_document.lambda_pull[0].json
}
