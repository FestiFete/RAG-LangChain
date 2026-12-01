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
    # Filtre d'attaques de prompt du BFF (C2, ADR-0096) : questions détectées (mode detect) ou bloquées (mode block),
    # et pannes du filtre (la question passe alors sans contrôle).
    PromptAttacks        = { pattern = "{ ($.message = \"answered\" || $.message = \"bad_request\") && ($.guardrail = \"detected\" || $.guardrail = \"blocked\") }", value = "1", log_group = var.log_group_name }
    GuardrailUnavailable = { pattern = "{ $.message = \"guardrail_unavailable\" }", value = "1", log_group = var.log_group_name }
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

# Le filtre d'attaques de prompt est en panne (C2, ADR-0096) : les questions passent sans contrôle.
resource "aws_cloudwatch_metric_alarm" "guardrail_unavailable" {
  alarm_name          = "${var.name}-guardrail-unavailable"
  alarm_description   = "Le filtre d'attaques de prompt ne répond pas : les questions passent sans contrôle. Voir les journaux « guardrail_unavailable » (champ guardrail_error)."
  namespace           = local.namespace
  metric_name         = "GuardrailUnavailable"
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

# Une rafale d'attaques détectées : quelqu'un sonde l'agent. Le seuil dépasse un passage du jeu adversarial
# (une quinzaine de détections), qui ne doit pas alerter à chaque déploiement.
resource "aws_cloudwatch_metric_alarm" "prompt_attacks" {
  alarm_name          = "${var.name}-prompt-attacks"
  alarm_description   = "Plus de ${var.prompt_attacks_per_hour_threshold} questions détectées comme attaques de prompt en 1 h : voir les journaux du BFF (champ guardrail)."
  namespace           = local.namespace
  metric_name         = "PromptAttacks"
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.prompt_attacks_per_hour_threshold
  comparison_operator = "GreaterThanThreshold"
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

# --- Alarmes AgentCore (C1c, ADR-0095) : Runtime, Gateway, mémoire, Cedar -------------------------------------
# Métriques publiées par AgentCore (espace AWS/Bedrock-AgentCore, gratuites). Une alarme par SIGNAL, qui additionne
# les séries concernées par un calcul de métriques : moins d'alarmes facturées, et un e-mail par problème. FILL(…, 0) :
# une série sans donnée (aucun appel) compte zéro au lieu d'effacer la somme.
locals {
  agentcore_alarms = var.agentcore == null ? 0 : 1
  ac               = var.agentcore
  agentcore_ns     = "AWS/Bedrock-AgentCore"
  runtime_dims = local.ac == null ? {} : {
    Name = local.ac.runtime_metric_name, Operation = "InvokeAgentRuntime", Resource = local.ac.runtime_arn
  }
  gateway_dims = local.ac == null ? {} : { Operation = "InvokeGateway", Protocol = "MCP", Resource = local.ac.gateway_arn }
}

# Erreurs côté AWS (5xx) du Runtime ou de la Gateway : le visiteur reçoit un 503 ou une réponse dégradée.
resource "aws_cloudwatch_metric_alarm" "agentcore_errors" {
  count = local.agentcore_alarms

  alarm_name          = "${var.name}-agentcore-system-errors"
  alarm_description   = "Erreurs système d'AgentCore (Runtime ou Gateway) sur 5 min."
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  metric_query {
    id          = "errors"
    expression  = "FILL(runtime, 0) + FILL(gateway, 0)"
    label       = "Erreurs système AgentCore"
    return_data = true
  }

  metric_query {
    id = "runtime"
    metric {
      namespace   = local.agentcore_ns
      metric_name = "SystemErrors"
      dimensions  = local.runtime_dims
      stat        = "Sum"
      period      = 300
    }
  }

  metric_query {
    id = "gateway"
    metric {
      namespace   = local.agentcore_ns
      metric_name = "SystemErrors"
      dimensions  = local.gateway_dims
      stat        = "Sum"
      period      = 300
    }
  }
}

# Erreurs système de la mémoire de conversation. AWS ne publie ces séries qu'à la première erreur, et la documentation
# n'en donne pas les dimensions : une requête Metrics Insights filtre sur la seule dimension « Resource », quelles que
# soient les autres (OR et IN n'y sont pas acceptés, d'où une alarme à part). Ses limitations remontent en 503 par
# l'agent : l'alarme upstream_unavailable les voit déjà.
resource "aws_cloudwatch_metric_alarm" "memory_errors" {
  count = local.agentcore_alarms

  alarm_name          = "${var.name}-memory-system-errors"
  alarm_description   = "Erreurs système de la mémoire de conversation (AgentCore Memory) sur 5 min."
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  metric_query {
    id          = "errors"
    expression  = "SELECT SUM(SystemErrors) FROM \"${local.agentcore_ns}\" WHERE Resource = '${local.ac.memory_arn}'"
    period      = 300
    label       = "Erreurs système de la mémoire"
    return_data = true
  }
}

# Limitations (quota de sessions ou d'appels) : les visiteurs reçoivent des 503 « réessayez ».
resource "aws_cloudwatch_metric_alarm" "agentcore_throttles" {
  count = local.agentcore_alarms

  alarm_name          = "${var.name}-agentcore-throttles"
  alarm_description   = "Appels limités par AgentCore (Runtime ou Gateway) sur 5 min."
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions

  metric_query {
    id          = "throttles"
    expression  = "FILL(runtime, 0) + FILL(gateway, 0)"
    label       = "Appels limités AgentCore"
    return_data = true
  }

  metric_query {
    id = "runtime"
    metric {
      namespace   = local.agentcore_ns
      metric_name = "Throttles"
      dimensions  = local.runtime_dims
      stat        = "Sum"
      period      = 300
    }
  }

  metric_query {
    id = "gateway"
    metric {
      namespace   = local.agentcore_ns
      metric_name = "Throttles"
      dimensions  = local.gateway_dims
      stat        = "Sum"
      period      = 300
    }
  }
}

# Un refus Cedar : l'agent a tenté un outil ou des arguments que la politique interdit (ADR-0076). En temps normal,
# il n'appelle que ce qui est permis : un refus signale une injection de prompt réussie… ou un test.
resource "aws_cloudwatch_metric_alarm" "cedar_denies" {
  count = local.agentcore_alarms

  alarm_name          = "${var.name}-cedar-deny"
  alarm_description   = "La politique Cedar de la Gateway a refusé un appel d'outil (injection de prompt possible) sur 5 min."
  namespace           = local.agentcore_ns
  metric_name         = "DenyDecisions"
  dimensions          = { OperationName = "AuthorizeAction", PolicyEngine = local.ac.policy_engine_id }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Une session = une microVM facturée (vCPU, et mémoire pendant 300 s d'inactivité) : trop de sessions, c'est la dépense
# du Runtime qui dérive, avant que le budget ne le voie (la facturation arrive avec ~24 h de retard).
resource "aws_cloudwatch_metric_alarm" "agentcore_sessions" {
  count = local.agentcore_alarms

  alarm_name          = "${var.name}-agentcore-sessions-high"
  alarm_description   = "Plus de ${var.sessions_per_hour_threshold} sessions du Runtime en une heure : la dépense du Runtime dérive."
  namespace           = local.agentcore_ns
  metric_name         = "Sessions"
  dimensions          = local.runtime_dims
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.sessions_per_hour_threshold
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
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
