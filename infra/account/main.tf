# Couche « account » : ce qui vaut pour TOUT le compte (ADR-0061, constats d'audit ARC-F2, MOD-F7, TF-F4).
# Le budget mensuel et le coupe-circuit (ADR-0054) protègent la Lambda de CHAQUE environnement. Couche
# appliquée à la main par l'administrateur, comme shared : la CI ne peut pas désarmer ce qui la surveille.

# Créé une fois hors de Terraform (aws ssm put-parameter) : l'adresse n'apparaît pas dans le dépôt.
data "aws_ssm_parameter" "alert_email" {
  name = "/${var.project}/shared/alert-email"
}

# Le rôle de la Lambda de chaque environnement, lu dans son contrat (ADR-0027).
data "aws_ssm_parameter" "api_role" {
  for_each = toset(var.environments)
  name     = "/${var.project}/${each.key}/api/role-name"
}

data "aws_caller_identity" "current" {}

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
  protected_role_names = [for p in data.aws_ssm_parameter.api_role : nonsensitive(p.value)]
  alerts_topic_arn     = aws_sns_topic.budget.arn

  depends_on = [aws_sns_topic_policy.budget] # Budgets vérifie qu'il peut publier
}

# --- Contrat publié (ADR-0027) -----------------------------------------------------------------------------
resource "aws_ssm_parameter" "contract" {
  # checkov:skip=CKV2_AWS_34:Contrat inter-couches : noms et ARN sans secret, lisibles par le rôle de plan (sans kms:Decrypt) ; les secrets sont en SecureString.
  for_each = {
    "budget-name"      = module.budget_guard.budget_name
    "budget-action-id" = module.budget_guard.action_id
    "budget-topic-arn" = aws_sns_topic.budget.arn
  }

  name        = "/${var.project}/account/${each.key}"
  description = "Contrat de la couche account : ${each.key}"
  type        = "String"
  value       = each.value
}
