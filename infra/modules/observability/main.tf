# Module « observability » : métriques métier tirées des journaux JSON, alarmes, notifications et tableau de bord
# (ADR-0031, ADR-0053). Il ne connaît ni l'environnement ni le compte.

data "aws_caller_identity" "current" {}

locals {
  namespace = "RAG/${var.name}" # espace des métriques métier
  # Coût Bedrock estimé (génération seulement ; les embeddings sont ~100× moins chers), en $ par période.
  cost_expression = "(input * ${var.price_input_per_million_usd} + output * ${var.price_output_per_million_usd}) / 1000000"
}

# --- Notifications -----------------------------------------------------------------------------------------
resource "aws_sns_topic" "alerts" {
  name = "${var.name}-alerts"

  # checkov:skip=CKV_AWS_26:Les alarmes CloudWatch ne peuvent pas publier vers un sujet chiffré par la clé gérée aws/sns ; une clé dédiée coûte ~1 $/mois pour des messages sans donnée sensible (noms d'alarmes, seuils).
}

data "aws_iam_policy_document" "alerts" {
  statement {
    sid       = "AllowCloudWatchToPublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alerts.arn]

    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com"] # les budgets ont leur sujet, dans la couche account (ADR-0061)
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "alerts" {
  arn    = aws_sns_topic.alerts.arn
  policy = data.aws_iam_policy_document.alerts.json
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# --- Métriques métier : chaque ligne « answered » des journaux JSON alimente des métriques -----------------
# Deux sources depuis AgentCore (P8.8, ADR-0085) : la fonction publique compte les issues vues du visiteur (questions,
# 500, 503) ; l'agent, lui seul, sait s'il a refusé et combien de tokens il a consommés. Sans agent séparé (ancienne
# Lambda), tout vient du même groupe.
locals {
  agent_log_group_name = coalesce(var.agent_log_group_name, var.log_group_name)
  log_metrics = {
    Questions      = { pattern = "{ $.message = \"answered\" }", value = "1", log_group = var.log_group_name }
    Refusals       = { pattern = "{ $.message = \"answered\" && $.refused IS TRUE }", value = "1", log_group = local.agent_log_group_name }
    InternalErrors = { pattern = "{ $.message = \"internal_error\" }", value = "1", log_group = var.log_group_name }
    # 503 : service amont limité, lent ou en pause (ADR-0064), distinct d'un défaut du code.
    UpstreamUnavailable = { pattern = "{ $.message = \"upstream_unavailable\" }", value = "1", log_group = var.log_group_name }
    InputTokens         = { pattern = "{ $.message = \"answered\" }", value = "$.input_tokens", log_group = local.agent_log_group_name }
    OutputTokens        = { pattern = "{ $.message = \"answered\" }", value = "$.output_tokens", log_group = local.agent_log_group_name }
  }
}

resource "aws_cloudwatch_log_metric_filter" "this" {
  for_each = local.log_metrics

  name           = "${var.name}-${each.key}"
  log_group_name = each.value.log_group
  pattern        = each.value.pattern

  metric_transformation {
    name      = each.key
    namespace = local.namespace
    value     = each.value.value
    unit      = "Count"
  }
}

# --- Alarmes -----------------------------------------------------------------------------------------------
locals {
  alarm_actions = [aws_sns_topic.alerts.arn]
  lambda_dims   = { FunctionName = var.function_name }
}

# Erreurs NON interceptées (timeout, mémoire, échec d'initialisation) : comptées par Lambda.
resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  alarm_name          = "${var.name}-lambda-errors"
  alarm_description   = "La Lambda échoue (timeout, mémoire, initialisation)."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = local.lambda_dims
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Erreurs INTERCEPTÉES par le gestionnaire (réponse 500) : invisibles pour la métrique Errors de Lambda.
resource "aws_cloudwatch_metric_alarm" "internal_errors" {
  alarm_name          = "${var.name}-internal-errors"
  alarm_description   = "Le gestionnaire renvoie des erreurs 500 (Bedrock, S3 Vectors…) : voir les journaux « internal_error »."
  namespace           = local.namespace
  metric_name         = "InternalErrors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  depends_on = [aws_cloudwatch_log_metric_filter.this]
}

# Réponses 503 : Bedrock ou S3 Vectors limité, lent, ou accès refusé (coupe-circuit, suspension) — ADR-0064.
resource "aws_cloudwatch_metric_alarm" "upstream_unavailable" {
  alarm_name          = "${var.name}-upstream-unavailable"
  alarm_description   = "Le gestionnaire renvoie des 503 (service amont limité, lent ou en pause) : voir les journaux « upstream_unavailable » (champ reason)."
  namespace           = local.namespace
  metric_name         = "UpstreamUnavailable"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  depends_on = [aws_cloudwatch_log_metric_filter.this]
}

# Requêtes refusées faute d'exécution disponible : le plafond (compte ou réservation) est atteint.
resource "aws_cloudwatch_metric_alarm" "throttles" {
  alarm_name          = "${var.name}-lambda-throttles"
  alarm_description   = "Des requêtes sont refusées (plafond d'exécutions simultanées atteint)."
  namespace           = "AWS/Lambda"
  metric_name         = "Throttles"
  dimensions          = local.lambda_dims
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Latence : 95 % des requêtes doivent finir bien avant le timeout.
resource "aws_cloudwatch_metric_alarm" "duration_p95" {
  alarm_name          = "${var.name}-lambda-duration-p95"
  alarm_description   = "La latence p95 approche le timeout de la fonction."
  namespace           = "AWS/Lambda"
  metric_name         = "Duration"
  dimensions          = local.lambda_dims
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 2
  threshold           = var.function_timeout_seconds * 1000 * 2 / 3
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Trafic anormal : beaucoup plus de questions que pour une démo.
resource "aws_cloudwatch_metric_alarm" "invocations" {
  alarm_name          = "${var.name}-lambda-invocations-high"
  alarm_description   = "Trafic anormalement élevé (abus possible) : vérifier le WAF et le coût."
  namespace           = "AWS/Lambda"
  metric_name         = "Invocations"
  dimensions          = local.lambda_dims
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.hourly_invocations_threshold
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Coût Bedrock estimé sur 24 h glissantes, calculé à partir des tokens journalisés (calcul de métriques).
resource "aws_cloudwatch_metric_alarm" "daily_cost" {
  alarm_name          = "${var.name}-bedrock-cost-daily"
  alarm_description   = "Coût Bedrock estimé (génération) supérieur à ${var.daily_cost_threshold_usd} $ sur 24 h."
  evaluation_periods  = 1
  threshold           = var.daily_cost_threshold_usd
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  metric_query {
    id          = "cost"
    expression  = local.cost_expression
    label       = "Coût Bedrock estimé (USD / 24 h)"
    return_data = true
  }

  metric_query {
    id = "input"
    metric {
      namespace   = local.namespace
      metric_name = "InputTokens"
      stat        = "Sum"
      period      = 86400
    }
  }

  metric_query {
    id = "output"
    metric {
      namespace   = local.namespace
      metric_name = "OutputTokens"
      stat        = "Sum"
      period      = 86400
    }
  }

  depends_on = [aws_cloudwatch_log_metric_filter.this]
}

# --- Tableau de bord ---------------------------------------------------------------------------------------
locals {
  fn = var.function_name
  # La fonction publique et, s'il est séparé, l'agent : une erreur de l'un ou de l'autre apparaît dans la même table.
  log_sources = join(" | ", [for group in distinct([var.log_group_name, local.agent_log_group_name]) : "SOURCE '${group}'"])
}

resource "aws_cloudwatch_dashboard" "this" {
  dashboard_name = var.name
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 8, height = 6
        properties = {
          title = "Questions, refus, erreurs internes", region = var.region, stat = "Sum", period = 300, view = "timeSeries"
          metrics = [
            [local.namespace, "Questions"],
            [local.namespace, "Refusals"],
            [local.namespace, "InternalErrors"],
          ]
        }
      },
      {
        type = "metric", x = 8, y = 0, width = 8, height = 6
        properties = {
          title = "Coût Bedrock estimé (USD par heure)", region = var.region, period = 3600, view = "timeSeries"
          metrics = [
            [{ expression = local.cost_expression, label = "USD / heure", id = "cost" }],
            [local.namespace, "InputTokens", { id = "input", stat = "Sum", visible = false }],
            [local.namespace, "OutputTokens", { id = "output", stat = "Sum", visible = false }],
          ]
        }
      },
      {
        type = "metric", x = 16, y = 0, width = 8, height = 6
        properties = {
          title = "Latence Lambda (ms)", region = var.region, period = 300, view = "timeSeries"
          metrics = [
            ["AWS/Lambda", "Duration", "FunctionName", local.fn, { stat = "p50", label = "p50" }],
            ["AWS/Lambda", "Duration", "FunctionName", local.fn, { stat = "p95", label = "p95" }],
          ]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 8, height = 6
        properties = {
          title = "Lambda : invocations, erreurs, limitations", region = var.region, stat = "Sum", period = 300, view = "timeSeries"
          metrics = [
            ["AWS/Lambda", "Invocations", "FunctionName", local.fn],
            ["AWS/Lambda", "Errors", "FunctionName", local.fn],
            ["AWS/Lambda", "Throttles", "FunctionName", local.fn],
          ]
        }
      },
      {
        type = "metric", x = 8, y = 6, width = 8, height = 6
        properties = {
          title = "CloudFront : requêtes et taux d'erreurs 5xx (%)", region = "us-east-1", period = 300, view = "timeSeries"
          metrics = [
            ["AWS/CloudFront", "Requests", "DistributionId", var.distribution_id, "Region", "Global", { stat = "Sum" }],
            ["AWS/CloudFront", "5xxErrorRate", "DistributionId", var.distribution_id, "Region", "Global", { stat = "Average", yAxis = "right" }],
          ]
        }
      },
      {
        type = "metric", x = 16, y = 6, width = 8, height = 6
        properties = {
          title = "WAF : requêtes autorisées et bloquées", region = "us-east-1", stat = "Sum", period = 300, view = "timeSeries"
          metrics = [
            ["AWS/WAFV2", "AllowedRequests", "WebACL", var.web_acl_name, "Rule", "ALL"],
            ["AWS/WAFV2", "BlockedRequests", "WebACL", var.web_acl_name, "Rule", "ALL"],
          ]
        }
      },
      {
        type = "log", x = 0, y = 12, width = 24, height = 6
        properties = {
          title  = "Dernières erreurs (journaux JSON)"
          region = var.region
          view   = "table"
          query  = "${local.log_sources} | fields @timestamp, level, message, errorType, errorMessage, request_id | filter level = 'ERROR' | sort @timestamp desc | limit 20"
        }
      },
    ]
  })
}
