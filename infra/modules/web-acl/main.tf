# Module « web-acl » : le pare-feu applicatif (AWS WAF) de la distribution CloudFront (ADR-0026 couche 1,
# ADR-0051). Portée CLOUDFRONT : l'appelant doit fournir un fournisseur AWS en us-east-1.
# Forfait CloudFront gratuit : 5 règles au plus (règles managées comprises), pas de filtre « byte match ».

resource "aws_wafv2_web_acl" "this" {
  name        = var.name
  description = "RAG demo protection: IP reputation, rate limits, managed rules" # ASCII uniquement (motif imposé par WAF)
  scope       = "CLOUDFRONT"

  default_action {
    allow {}
  }

  # --- Règles managées par AWS (elles bloquent selon leurs propres règles) -----------------------------
  # Priorité 0 : adresses connues pour des activités malveillantes
  rule {
    name     = "AWSManagedRulesAmazonIpReputationList"
    priority = 0

    override_action {
      none {} # on applique les actions du groupe (blocage), sans les passer en simple comptage
    }

    statement {
      managed_rule_group_statement {
        vendor_name = "AWS"
        name        = "AWSManagedRulesAmazonIpReputationList"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${var.name}-AWSManagedRulesAmazonIpReputationList"
      sampled_requests_enabled   = true
    }
  }

  # --- Limite par IP : borne la dépense Bedrock d'un même visiteur et les inondations (HTTP flood) ---------
  # Tous chemins confondus : le forfait gratuit refuse les filtres de portée (« byte match » sur /api/).
  # Le WAF inspecte AVANT le cache : une visite de la page compte 3 requêtes (HTML, JS, CSS).
  rule {
    name     = "rate-limit"
    priority = 1

    action {
      block {}
    }

    statement {
      rate_based_statement {
        limit                 = var.rate_limit
        evaluation_window_sec = var.rate_window_seconds
        aggregate_key_type    = "IP"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${var.name}-rate-limit"
      sampled_requests_enabled   = true
    }
  }

  # Priorité 2 : règles OWASP courantes (XSS, injections, tailles excessives…)
  rule {
    name     = "AWSManagedRulesCommonRuleSet"
    priority = 2

    override_action {
      none {} # on applique les actions du groupe (blocage), sans les passer en simple comptage
    }

    statement {
      managed_rule_group_statement {
        vendor_name = "AWS"
        name        = "AWSManagedRulesCommonRuleSet"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${var.name}-AWSManagedRulesCommonRuleSet"
      sampled_requests_enabled   = true
    }
  }

  # Priorité 3 : charges malveillantes connues (Log4Shell…)
  rule {
    name     = "AWSManagedRulesKnownBadInputsRuleSet"
    priority = 3

    override_action {
      none {} # on applique les actions du groupe (blocage), sans les passer en simple comptage
    }

    statement {
      managed_rule_group_statement {
        vendor_name = "AWS"
        name        = "AWSManagedRulesKnownBadInputsRuleSet"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${var.name}-AWSManagedRulesKnownBadInputsRuleSet"
      sampled_requests_enabled   = true
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = var.name
    sampled_requests_enabled   = true
  }

  # checkov:skip=CKV2_AWS_31:Pas de journalisation des requêtes (coût, adresses IP = données personnelles) ; métriques et échantillons actifs ; réexaminé à l'audit (P7).
}
