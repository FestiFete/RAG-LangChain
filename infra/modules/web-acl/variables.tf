variable "name" {
  description = "Nom du web ACL (et préfixe des métriques CloudWatch)."
  type        = string
}

variable "rate_limit" {
  description = "Requêtes autorisées par adresse IP sur la fenêtre (tous chemins) ; au-delà, l'IP est bloquée tant qu'elle dépasse."
  type        = number
  default     = 30

  validation {
    condition     = var.rate_limit >= 10
    error_message = "Le WAF impose un minimum de 10 requêtes par fenêtre."
  }
}

variable "rate_window_seconds" {
  description = "Fenêtre d'évaluation des limites de débit, en secondes."
  type        = number
  default     = 300

  validation {
    condition     = contains([60, 120, 300, 600], var.rate_window_seconds)
    error_message = "60, 120, 300 ou 600 secondes."
  }
}
