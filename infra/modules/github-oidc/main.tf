# Module « github-oidc » : GitHub Actions s'authentifie auprès d'AWS SANS clé stockée (ADR-0029, ADR-0056).
# GitHub signe un jeton OIDC décrivant le contexte de l'exécution (dépôt, PR, environnement) ; AWS STS le vérifie
# et le troque contre des identifiants temporaires d'un rôle, si les conditions de confiance correspondent.

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition
  issuer     = "token.actions.githubusercontent.com"

  # Sujet IMMUABLE (réglage du dépôt « use_immutable_subject ») : propriétaire et dépôt suivis de leurs
  # identifiants numériques. Un dépôt renommé, ou supprimé puis recréé sous le même nom, ne correspond plus.
  repo_parts = split("/", var.github_repository)
  subject_prefix = format("repo:%s@%d/%s@%d", local.repo_parts[0], var.github_repository_ids.owner,
  local.repo_parts[1], var.github_repository_ids.repository)
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://${local.issuer}"
  client_id_list = ["sts.amazonaws.com"] # audience attendue dans le jeton
  # Pas d'empreinte (thumbprint) : AWS valide le certificat de GitHub par ses propres autorités de confiance.
}

# --- Confiance : quel jeton GitHub peut endosser quel rôle ----------------------------------------------------
data "aws_iam_policy_document" "trust" {
  for_each = {
    plan   = ["${local.subject_prefix}:pull_request"]
    deploy = [for e in var.deploy_environments : "${local.subject_prefix}:environment:${e}"]
  }

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.issuer}:aud"
      values   = ["sts.amazonaws.com"]
    }

    # « sub » décrit le contexte : sans cette condition, N'IMPORTE QUEL dépôt GitHub pourrait endosser le rôle.
    condition {
      test     = "StringEquals"
      variable = "${local.issuer}:sub"
      values   = each.value
    }
  }
}

# --- Rôle de PLAN (pull requests) : lecture seule ------------------------------------------------------------
resource "aws_iam_role" "plan" {
  name                 = "${var.name_prefix}-plan"
  description          = "GitHub Actions (PR) : terraform plan en lecture seule"
  assume_role_policy   = data.aws_iam_policy_document.trust["plan"].json
  max_session_duration = var.max_session_seconds
}

resource "aws_iam_role_policy_attachment" "plan_read_only" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/ReadOnlyAccess"
}

# ReadOnlyAccess permet de lire les paramètres SSM, y compris SecureString : on interdit explicitement les secrets.
data "aws_iam_policy_document" "plan_deny_secrets" {
  count = length(var.protected_parameter_paths) > 0 ? 1 : 0

  statement {
    sid       = "DenyReadingSecrets"
    effect    = "Deny"
    actions   = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath", "ssm:GetParameterHistory"]
    resources = [for p in var.protected_parameter_paths : "arn:${local.partition}:ssm:*:${local.account_id}:parameter${p}"]
  }
}

resource "aws_iam_role_policy" "plan_deny_secrets" {
  count  = length(var.protected_parameter_paths) > 0 ? 1 : 0
  name   = "deny-secrets"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_deny_secrets[0].json
}

# ReadOnlyAccess ne couvre pas les services récents : Terraform ne pourrait pas rafraîchir leurs ressources.
# S3 Vectors : métadonnées seulement (ni GetVectors, ni QueryVectors, ni ListVectors : pas de contenu).
data "aws_iam_policy_document" "plan_read_recent_services" {
  statement {
    sid = "ReadRecentServicesMetadata"
    actions = [
      "s3vectors:GetVectorBucket",
      "s3vectors:GetVectorBucketPolicy",
      "s3vectors:GetIndex",
      "s3vectors:ListVectorBuckets",
      "s3vectors:ListIndexes",
      "s3vectors:ListTagsForResource",
      "pricingplanmanager:Get*", # forfaits CloudFront : abonnement et palier, sans donnée sensible
      "pricingplanmanager:List*",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "plan_read_recent_services" {
  name   = "read-recent-services"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_read_recent_services.json
}

# --- Rôle de DÉPLOIEMENT (environnements GitHub protégés) ------------------------------------------------------
resource "aws_iam_role" "deploy" {
  name                 = "${var.name_prefix}-deploy"
  description          = "GitHub Actions (environnements protégés) : terraform apply, envoi d'images"
  assume_role_policy   = data.aws_iam_policy_document.trust["deploy"].json
  max_session_duration = var.max_session_seconds
}

# Tous les services, SAUF IAM, Organizations et la gestion du compte.
resource "aws_iam_role_policy_attachment" "deploy_power_user" {
  role       = aws_iam_role.deploy.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/PowerUserAccess"
}

# IAM, mais seulement pour les rôles et politiques DU PROJET (rag-*) : pas pour les rôles de la CI eux-mêmes.
data "aws_iam_policy_document" "deploy_iam" {
  statement {
    sid = "ManageProjectRoles"
    actions = [
      "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateRole", "iam:UpdateAssumeRolePolicy",
      "iam:TagRole", "iam:UntagRole", "iam:ListRoleTags",
      "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRolePolicy", "iam:ListRolePolicies",
      "iam:ListAttachedRolePolicies", "iam:ListInstanceProfilesForRole", "iam:PassRole",
    ]
    resources = ["arn:${local.partition}:iam::${local.account_id}:role/${var.managed_resource_prefix}*"]
  }

  # Attacher une politique à un rôle du projet : seulement une politique DU PROJET (jamais AdministratorAccess).
  statement {
    sid       = "AttachOnlyProjectPolicies"
    actions   = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    resources = ["arn:${local.partition}:iam::${local.account_id}:role/${var.managed_resource_prefix}*"]

    condition {
      test     = "ArnLike"
      variable = "iam:PolicyARN"
      values   = ["arn:${local.partition}:iam::${local.account_id}:policy/${var.managed_resource_prefix}*"]
    }
  }

  statement {
    sid = "ManageProjectPolicies"
    actions = [
      "iam:CreatePolicy", "iam:DeletePolicy", "iam:GetPolicy", "iam:GetPolicyVersion", "iam:ListPolicyVersions",
      "iam:CreatePolicyVersion", "iam:DeletePolicyVersion", "iam:TagPolicy", "iam:UntagPolicy", "iam:ListPolicyTags",
    ]
    resources = ["arn:${local.partition}:iam::${local.account_id}:policy/${var.managed_resource_prefix}*"]
  }
}

resource "aws_iam_role_policy" "deploy_iam" {
  name   = "manage-project-iam"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy_iam.json
}
