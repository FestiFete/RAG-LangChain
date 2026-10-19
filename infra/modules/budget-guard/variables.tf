variable "name" {
  description = "Préfixe des noms (budget, politique, rôle d'exécution), ex. rag-dev."
  type        = string
}

variable "monthly_limit_usd" {
  description = "Budget mensuel du compte, en dollars (ADR-0021 : démo à moins de 20-30 € par mois)."
  type        = number
  default     = 20
}

variable "alert_thresholds_percent" {
  description = "Seuils d'alerte sur la dépense RÉELLE, en % du budget (e-mails, sans action)."
  type        = list(number)
  default     = [50, 80]
}

variable "circuit_breaker_threshold_percent" {
  description = "Seuil (% du budget, dépense réelle) au-delà duquel Bedrock est coupé pour les rôles protégés."
  type        = number
  default     = 100
}

variable "protected_role_names" {
  description = "Rôles IAM auxquels la politique de refus de Bedrock est attachée quand le seuil est franchi."
  type        = list(string)

  validation {
    condition     = length(var.protected_role_names) > 0
    error_message = "Au moins un rôle à protéger."
  }
}

variable "alerts_topic_arn" {
  description = "Sujet SNS qui reçoit les alertes du budget et la notification d'exécution de l'action."
  type        = string
}
