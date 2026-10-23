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

variable "api_component" {
  description = "Contrat de la fonction derrière /api/* : « api » (ancienne Lambda d'agent) ou « bff » (BFF devant AgentCore Runtime, P8.6c, ADR-0083). Revenir en arrière = changer cette valeur."
  type        = string
  default     = "api"

  validation {
    condition     = contains(["api", "bff"], var.api_component)
    error_message = "api ou bff."
  }
}
