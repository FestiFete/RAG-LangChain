# Couche « account » : ce qui vaut pour TOUT le compte (ADR-0061, constats d'audit ARC-F2, MOD-F7, TF-F4).
# Le budget mensuel et le coupe-circuit (ADR-0054) protègent les rôles qui appellent Bedrock dans CHAQUE
# environnement ; Transaction Search (P8.8, ADR-0085) envoie les traces de tout le compte dans CloudWatch.
# Couche appliquée à la main par l'administrateur, comme shared : la CI ne peut pas désarmer ce qui la surveille.

# Créé une fois hors de Terraform (aws ssm put-parameter) : l'adresse n'apparaît pas dans le dépôt.
data "aws_ssm_parameter" "alert_email" {
  name = "/${var.project}/shared/alert-email"
}

# Les rôles qui appellent Bedrock, lus dans les contrats publiés (ADR-0027) : l'ancienne Lambda (api), l'agent sur
# AgentCore Runtime (agent) et les outils (tools, embeddings de la recherche). Seules les couches PRÉSENTES comptent :
# pendant la migration (P8), dev n'a plus de couche app et prod n'a pas encore d'agent.
data "aws_ssm_parameters_by_path" "contracts" {
  path      = "/${var.project}"
  recursive = true
}

locals {
  role_contracts = [for pair in setproduct(var.environments, var.bedrock_components) : "/${var.project}/${pair[0]}/${pair[1]}/role-name"]
  protected_roles = sort([
    for i, name in data.aws_ssm_parameters_by_path.contracts.names :
    nonsensitive(data.aws_ssm_parameters_by_path.contracts.values[i]) if contains(local.role_contracts, name)
  ])
}

# Un environnement sans aucun rôle protégé : sa dépense Bedrock échapperait au coupe-circuit.
check "every_environment_is_protected" {
  assert {
    condition = alltrue([
      for env in var.environments :
      anytrue([for c in var.bedrock_components : contains(data.aws_ssm_parameters_by_path.contracts.names, "/${var.project}/${env}/${c}/role-name")])
    ])
    error_message = "Un environnement de var.environments n'a publié aucun rôle qui appelle Bedrock (contrats api, agent, tools) : il n'est pas protégé."
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# --- Notifications du budget (sujet propre au compte, indépendant de chaque environnement) ---------------------
resource "aws_sns_topic" "budget" {
  # checkov:skip=CKV_AWS_26:Budgets ne peut publier vers un sujet chiffré qu'avec une clé KMS dédiée (~1 $/mois) ; messages sans donnée sensible (montants, seuils).
  name = "${var.project}-account-budget"
}

data "aws_iam_policy_document" "budget_topic" {
  statement {
    sid       = "AllowBudgetsToPublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.budget.arn]

    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "budget" {
  arn    = aws_sns_topic.budget.arn
  policy = data.aws_iam_policy_document.budget_topic.json
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.budget.arn
  protocol  = "email"
  endpoint  = data.aws_ssm_parameter.alert_email.value # reste sensible : masqué dans le plan
}

# --- Budget et coupe-circuit du compte (ADR-0054) ----------------------------------------------------------
module "budget_guard" {
  source = "../modules/budget-guard"

  name                 = "${var.project}-account"
  monthly_limit_usd    = var.monthly_budget_usd
  protected_role_names = local.protected_roles
  alerts_topic_arn     = aws_sns_topic.budget.arn

  depends_on = [aws_sns_topic_policy.budget] # Budgets vérifie qu'il peut publier
}

# --- Transaction Search (P8.8, ADR-0085) : les traces de tout le compte dans CloudWatch Logs -----------------
# Préalable à AgentCore Observability : sans lui, ni traces de l'agent, de la Gateway et de la mémoire, ni tableau de
# bord GenAI Observability. Réglage du COMPTE, par région : X-Ray écrit chaque trace dans le groupe aws/spans (au prix
# des traces, 0,35 $/Go), et en indexe une part pour la recherche (1 % gratuit). Le préfixe « aws/ » est réservé :
# X-Ray crée lui-même aws/spans, avec 30 jours de conservation (constaté ; Terraform ne peut pas le créer avant).
# ⚠️ Retirer ces ressources de Terraform ne désactive rien : « everything.sh down » remet la destination à XRay.
locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
}

# X-Ray, et lui seul, pour CE compte, écrit dans aws/spans (et dans le groupe d'Application Signals).
data "aws_iam_policy_document" "xray_spans" {
  statement {
    sid     = "TransactionSearchXRayAccess"
    actions = ["logs:PutLogEvents"]
    resources = [
      "arn:aws:logs:${local.region}:${local.account_id}:log-group:aws/spans:*",
      "arn:aws:logs:${local.region}:${local.account_id}:log-group:/aws/application-signals/data:*",
    ]

    principals {
      type        = "Service"
      identifiers = ["xray.amazonaws.com"]
    }

    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:xray:${local.region}:${local.account_id}:*"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_cloudwatch_log_resource_policy" "xray_spans" {
  policy_name     = "TransactionSearchXRayAccess"
  policy_document = data.aws_iam_policy_document.xray_spans.json
}

resource "aws_xray_trace_segment_destination" "this" {
  destination = "CloudWatchLogs"

  depends_on = [aws_cloudwatch_log_resource_policy.xray_spans] # X-Ray vérifie qu'il peut écrire
}

# La règle « Default » existe dans tout compte : Terraform en fixe le pourcentage.
resource "aws_xray_indexing_rule" "default" {
  name = "Default"

  rule {
    probabilistic {
      desired_sampling_percentage = var.trace_indexing_percent
    }
  }

  depends_on = [aws_xray_trace_segment_destination.this]
}

# --- Contrat publié (ADR-0027) -----------------------------------------------------------------------------
module "contract" {
  source = "../modules/contract-publish"

  project     = var.project
  scope       = "account"
  description = "Contrat de la couche account"
  values = {
    "budget-name"      = module.budget_guard.budget_name
    "budget-action-id" = module.budget_guard.action_id
    "budget-topic-arn" = aws_sns_topic.budget.arn
  }
}
