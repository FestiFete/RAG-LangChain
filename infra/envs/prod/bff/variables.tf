variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM). Fixé dans terraform.tfvars, jamais par défaut : une couche copiée vers un autre environnement doit le déclarer (ADR-0062)."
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

variable "reserved_concurrency" {
  description = "Exécutions réservées et plafonnées du BFF (questions traitées en même temps)."
  type        = number
  default     = null
}

variable "guardrail_tiers" {
  description = "Niveaux de guardrail à créer (CLASSIC, STANDARD) : les deux pour les comparer, un seul ensuite."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for t in var.guardrail_tiers : contains(["CLASSIC", "STANDARD"], t)])
    error_message = "CLASSIC ou STANDARD."
  }
}

variable "guardrail_tier" {
  description = "Niveau du guardrail que le BFF applique à la question ; null : pas de filtre."
  type        = string
  default     = null

  validation {
    condition     = var.guardrail_tier == null || contains(var.guardrail_tiers, coalesce(var.guardrail_tier, "-"))
    error_message = "Le niveau appliqué doit faire partie de guardrail_tiers."
  }
}

variable "guardrail_mode" {
  description = "detect : signaler sans bloquer (mesure des faux positifs) ; block : refuser la question (400)."
  type        = string
  default     = "detect"
}

variable "guardrail_strength" {
  description = "Sensibilité du filtre : LOW, MEDIUM ou HIGH."
  type        = string
  default     = "HIGH"
}
