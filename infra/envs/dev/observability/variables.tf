variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM)."
  type        = string
  default     = "dev"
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

variable "monthly_budget_usd" {
  description = "Budget mensuel du compte, en dollars ; à 100 %, Bedrock est coupé pour la Lambda (ADR-0054)."
  type        = number
  default     = 20
}
