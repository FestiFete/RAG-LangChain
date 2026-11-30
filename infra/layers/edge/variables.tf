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


variable "rate_limit" {
  description = "Requêtes autorisées par adresse IP sur 5 minutes, tous chemins (ADR-0051) : une visite = 3 requêtes, puis 1 par question."
  type        = number
  default     = 30
}

variable "pricing_plan_tier" {
  description = "Forfait CloudFront à prix fixe (FREE, PRO…) ; null = paiement à l'usage (ADR-0051)."
  type        = string
  default     = "FREE"

  validation {
    condition     = var.pricing_plan_tier == null || contains(["FREE", "PRO", "BUSINESS", "PREMIUM"], coalesce(var.pricing_plan_tier, "FREE"))
    error_message = "FREE, PRO, BUSINESS, PREMIUM ou null."
  }
}

variable "api_function_alias" {
  description = "Alias de la Lambda servi par sa Function URL : même valeur que alias_name du module rag-api (« live », ADR-0065)."
  type        = string
  default     = "live"
}
