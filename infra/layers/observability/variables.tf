variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM)."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "dev ou prod."
  }
}

variable "region" {
  description = "Région AWS (ADR-0030)."
  type        = string
  default     = "eu-west-3"
}

variable "daily_cost_threshold_usd" {
  description = "Alarme de coût Bedrock estimé, en dollars par 24 h (ADR-0053)."
  type        = number
  default     = 1
}
