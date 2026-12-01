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

# ReadOnlyAccess lit aussi les CONVERSATIONS des visiteurs : traces avec contenu (dev), journaux de l'agent, mémoire
# (P8.10, ADR-0087, constaté par le simulateur). Une pull request n'en a pas besoin pour planifier : refusé.
# Décrire les ressources (groupes, mémoire) reste permis : c'est ce que lit Terraform.
data "aws_iam_policy_document" "plan_deny_content" {
  count = length(var.content_log_group_patterns) > 0 ? 1 : 0

  statement {
    sid    = "DenyReadingConversationLogs"
    effect = "Deny"
    actions = [
      "logs:GetLogEvents", "logs:FilterLogEvents", "logs:StartQuery", "logs:StartLiveTail", "logs:GetLogRecord",
      "logs:Unmask",
    ]
    resources = [for p in var.content_log_group_patterns : "arn:${local.partition}:logs:*:${local.account_id}:log-group:${p}"]
  }

  statement {
    sid    = "DenyReadingConversationMemory"
    effect = "Deny"
    actions = [
      "bedrock-agentcore:ListEvents", "bedrock-agentcore:GetEvent", "bedrock-agentcore:ListMemoryRecords",
      "bedrock-agentcore:GetMemoryRecord", "bedrock-agentcore:RetrieveMemoryRecords",
    ]
    resources = ["arn:${local.partition}:bedrock-agentcore:*:${local.account_id}:memory/*"]
  }

  # Les fichiers de la piste CloudTrail : un événement de données d'AgentCore porte le corps des requêtes.
  dynamic "statement" {
    for_each = length(var.content_bucket_patterns) > 0 ? [1] : []
    content {
      sid       = "DenyReadingAuditTrail"
      effect    = "Deny"
      actions   = ["s3:GetObject", "s3:GetObjectVersion"]
      resources = [for b in var.content_bucket_patterns : "arn:${local.partition}:s3:::${b}/*"]
    }
  }

  # Les traces X-Ray : leurs segments portent les attributs des spans, donc le contenu en dev.
  statement {
    sid       = "DenyReadingTraces"
    effect    = "Deny"
    actions   = ["xray:BatchGetTraces", "xray:GetTraceGraph"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "plan_deny_content" {
  count  = length(var.content_log_group_patterns) > 0 ? 1 : 0
  name   = "deny-conversation-content"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_deny_content[0].json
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

# --- Limite de permissions des rôles du projet (ADR-0060, constat d'audit SEC-F1) ---------------------------------
# Plafond de TOUT rôle rag-* créé ou modifié par la CI : même avec une politique « *:* » et une confiance
# vers l'extérieur, un tel rôle ne pourrait faire que ce que permet cette limite. Son nom commence par le
# préfixe de la CI (pas par rag-) : le rôle déployeur ne peut ni la modifier, ni la supprimer.
resource "aws_iam_policy" "workload_boundary" {
  name        = "${var.name_prefix}-workload-boundary"
  description = "Limite de permissions des roles ${var.managed_resource_prefix}* geres par la CI"
  policy      = var.workload_boundary_policy_json
}

locals {
  # Rôles que la CI peut gérer : par défaut tous les rôles du projet ; en pratique, seulement ceux qu'elle
  # déploie (ex. rag-*-api), tous couverts par le coupe-circuit. Les autres restent à l'administrateur.
  project_roles = [for p in coalesce(var.managed_role_name_patterns, ["${var.managed_resource_prefix}*"]) :
  "arn:${local.partition}:iam::${local.account_id}:role/${p}"]
  project_policies = "arn:${local.partition}:iam::${local.account_id}:policy/${var.managed_resource_prefix}*"
}

# IAM, mais seulement pour les rôles et politiques DU PROJET (rag-*) : pas pour les rôles de la CI eux-mêmes.
data "aws_iam_policy_document" "deploy_iam" {
  # Lecture et réglages sans effet sur les droits.
  statement {
    sid = "ReadAndTagProjectRoles"
    actions = [
      # Pas d'UpdateAssumeRolePolicy (SEC-F12, ADR-0090) : les confiances sont fixes (principaux de service) ; les
      # réécrire ouvrirait une porte dérobée durable. Une confiance à changer passe par l'administrateur.
      "iam:GetRole", "iam:UpdateRole", "iam:TagRole", "iam:UntagRole",
      "iam:ListRoleTags", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole",
    ]
    resources = local.project_roles
  }

  # Confier un rôle du projet à un service : seulement aux services que la CI déploie.
  statement {
    sid       = "PassProjectRolesToDeployedServices"
    actions   = ["iam:PassRole"]
    resources = local.project_roles

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = var.pass_role_services
    }
  }

  # Tout ce qui DONNE des droits à un rôle du projet exige que la limite soit posée sur ce rôle
  # (condition iam:PermissionsBoundary, évaluée sur le rôle visé) : sans elle, la requête est refusée.
  statement {
    sid = "ChangeProjectRolesOnlyWithinBoundary"
    actions = [
      "iam:CreateRole", "iam:DeleteRole", "iam:PutRolePolicy", "iam:DeleteRolePolicy",
      "iam:PutRolePermissionsBoundary",
    ]
    resources = local.project_roles

    condition {
      test     = "StringEquals"
      variable = "iam:PermissionsBoundary"
      values   = [aws_iam_policy.workload_boundary.arn]
    }
  }

  # Attacher une politique à un rôle du projet : seulement une politique DU PROJET (jamais AdministratorAccess),
  # et seulement sur un rôle qui porte la limite.
  statement {
    sid       = "AttachOnlyProjectPoliciesWithinBoundary"
    actions   = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    resources = local.project_roles

    condition {
      test     = "ArnLike"
      variable = "iam:PolicyARN"
      values   = [local.project_policies]
    }

    condition {
      test     = "StringEquals"
      variable = "iam:PermissionsBoundary"
      values   = [aws_iam_policy.workload_boundary.arn]
    }
  }

  statement {
    sid = "ManageProjectPolicies"
    actions = [
      "iam:CreatePolicy", "iam:DeletePolicy", "iam:GetPolicy", "iam:GetPolicyVersion", "iam:ListPolicyVersions",
      "iam:CreatePolicyVersion", "iam:DeletePolicyVersion", "iam:TagPolicy", "iam:UntagPolicy", "iam:ListPolicyTags",
    ]
    resources = [local.project_policies]
  }

  # Refus explicites (l'emportent sur tout « Allow », PowerUserAccess compris) : la CI ne peut ni retirer la
  # limite d'un rôle, ni désarmer le coupe-circuit budgétaire (ADR-0054).
  statement {
    sid       = "NeverRemoveBoundary"
    effect    = "Deny"
    actions   = ["iam:DeleteRolePermissionsBoundary"]
    resources = ["*"]
  }

  dynamic "statement" {
    for_each = length(var.protected_policy_arn_patterns) > 0 ? [1] : []
    content {
      sid       = "NeverDetachTheBreaker"
      effect    = "Deny"
      actions   = ["iam:DetachRolePolicy"]
      resources = ["*"]

      condition {
        test     = "ArnLike"
        variable = "iam:PolicyARN"
        values   = var.protected_policy_arn_patterns
      }
    }
  }

  dynamic "statement" {
    for_each = length(var.protected_policy_arn_patterns) > 0 ? [1] : []
    content {
      sid       = "NeverRewriteTheBreaker"
      effect    = "Deny"
      actions   = ["iam:CreatePolicyVersion", "iam:DeletePolicy", "iam:DeletePolicyVersion", "iam:SetDefaultPolicyVersion"]
      resources = var.protected_policy_arn_patterns
    }
  }

  statement {
    sid       = "NeverTouchBudgets"
    effect    = "Deny"
    actions   = ["budgets:ModifyBudget", "budgets:CreateBudgetAction", "budgets:UpdateBudgetAction", "budgets:DeleteBudgetAction", "budgets:ExecuteBudgetAction"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy_iam" {
  name   = "manage-project-iam"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy_iam.json
}
