# Module « budget-guard » : budget mensuel du compte et COUPE-CIRCUIT budgétaire (ADR-0026 couche 6, ADR-0054).
# Au-delà du seuil, AWS Budgets attache automatiquement une politique qui interdit Bedrock (et l'appel du Runtime
# AgentCore) aux rôles protégés :
# la dépense s'arrête même si toutes les autres protections ont cédé.

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  role_arns  = [for r in var.protected_role_names : "arn:${data.aws_partition.current.partition}:iam::${local.account_id}:role/${r}"]
}

# --- La politique de refus, attachée seulement quand le seuil est franchi ---------------------------------
# Un refus explicite (Deny) l'emporte toujours sur une autorisation (Allow) : le rôle garde ses droits, mais
# Bedrock devient inaccessible.
data "aws_iam_policy_document" "deny_bedrock" {
  statement {
    sid    = "BudgetCircuitBreakerDenyBedrock"
    effect = "Deny"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
      "bedrock:Converse",
      "bedrock:ConverseStream",
      "bedrock:ApplyGuardrail", # le filtre de la question (BFF, C2, ADR-0096) : facturé à chaque appel
    ]
    resources = ["*"]
  }

  # L'appelant du Runtime (le BFF) est coupé aussi (C1, ADR-0093) : sans lui, l'agent n'est plus invoqué, et le Runtime
  # (vCPU, mémoire) ni la mémoire de conversation ne coûtent plus rien. Le visiteur reçoit un 503 propre du BFF.
  statement {
    sid       = "BudgetCircuitBreakerDenyAgentRuntime"
    effect    = "Deny"
    actions   = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "deny_bedrock" {
  name        = "${var.name}-deny-bedrock"
  description = "Coupe-circuit budgétaire : interdit Bedrock (attachée par AWS Budgets au-delà du seuil)" # changer la description remplacerait la politique
  policy      = data.aws_iam_policy_document.deny_bedrock.json
}

# --- Le rôle qu'AWS Budgets endosse pour attacher (ou détacher) cette politique, et rien d'autre ----------
data "aws_iam_policy_document" "budgets_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_iam_role" "budgets_action" {
  name               = "${var.name}-budgets-action"
  description        = "Endossé par AWS Budgets pour appliquer le coupe-circuit Bedrock"
  assume_role_policy = data.aws_iam_policy_document.budgets_assume.json
}

data "aws_iam_policy_document" "budgets_action" {
  statement {
    sid       = "AttachOnlyTheDenyPolicyToProtectedRoles"
    actions   = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    resources = local.role_arns

    condition {
      test     = "ArnEquals"
      variable = "iam:PolicyARN"
      values   = [aws_iam_policy.deny_bedrock.arn]
    }
  }
}

resource "aws_iam_role_policy" "budgets_action" {
  name   = "attach-deny-bedrock"
  role   = aws_iam_role.budgets_action.id
  policy = data.aws_iam_policy_document.budgets_action.json
}

# --- Budget mensuel du compte -------------------------------------------------------------------------------
resource "aws_budgets_budget" "monthly" {
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  # Consommation BRUTE : des crédits (promotion, geste commercial) masqueraient la dépense réelle et
  # empêcheraient le coupe-circuit de se déclencher.
  cost_types {
    include_credit = false
    include_refund = false
  }

  # Alertes précoces sur la dépense réelle.
  dynamic "notification" {
    for_each = var.alert_thresholds_percent
    content {
      comparison_operator       = "GREATER_THAN"
      threshold                 = notification.value
      threshold_type            = "PERCENTAGE"
      notification_type         = "ACTUAL"
      subscriber_sns_topic_arns = [var.alerts_topic_arn]
    }
  }

  # Prévision : la tendance du mois dépasse le budget.
  notification {
    comparison_operator       = "GREATER_THAN"
    threshold                 = 100
    threshold_type            = "PERCENTAGE"
    notification_type         = "FORECASTED"
    subscriber_sns_topic_arns = [var.alerts_topic_arn]
  }
}

# --- Le coupe-circuit : action AUTOMATIQUE au franchissement du seuil -------------------------------------
resource "aws_budgets_budget_action" "deny_bedrock" {
  budget_name        = aws_budgets_budget.monthly.name
  action_type        = "APPLY_IAM_POLICY"
  approval_model     = "AUTOMATIC" # pas d'intervention humaine : la nuit ou le week-end aussi
  notification_type  = "ACTUAL"
  execution_role_arn = aws_iam_role.budgets_action.arn

  action_threshold {
    action_threshold_type  = "PERCENTAGE"
    action_threshold_value = var.circuit_breaker_threshold_percent
  }

  definition {
    iam_action_definition {
      policy_arn = aws_iam_policy.deny_bedrock.arn
      roles      = var.protected_role_names
    }
  }

  subscriber {
    subscription_type = "SNS"
    address           = var.alerts_topic_arn
  }

  depends_on = [aws_iam_role_policy.budgets_action]
}
