variable "function_name" {
  description = "Nom de la fonction Lambda (aussi nom du rôle IAM, que le Runtime accepte d'avance, et du groupe de journaux)."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9-_]{1,64}$", var.function_name))
    error_message = "1 à 64 caractères : lettres, chiffres, tirets et soulignés."
  }
}

variable "source_dir" {
  description = "Dossier du paquet Python (ses fichiers .py sont mis dans le zip)."
  type        = string
}

variable "package_name" {
  description = "Nom du paquet Python dans le zip (le gestionnaire est <package_name>.handler.handler)."
  type        = string
  default     = "rag_bff"
}

variable "runtime" {
  description = "Runtime Lambda (fournit boto3)."
  type        = string
  default     = "python3.13"
}

variable "memory_size" {
  description = "Mémoire, en Mo (aussi la part de processeur) : le BFF ne fait qu'un appel réseau."
  type        = number
  default     = 256
}

variable "timeout" {
  description = "Délai maximal, en secondes ; le délai de lecture du Runtime est 5 s de moins (le BFF répond avant d'être coupé)."
  type        = number
  default     = 30

  validation {
    condition     = var.timeout > 10 && var.timeout <= 60
    error_message = "Entre 11 et 60 s (CloudFront attend 60 s au plus)."
  }
}

variable "reserved_concurrency" {
  description = "Exécutions réservées et plafonnées (questions traitées en même temps) ; null : pas de réservation."
  type        = number
  default     = null
}

variable "log_retention_days" {
  description = "Conservation des journaux, en jours."
  type        = number
  default     = 14
}

variable "alias_name" {
  description = "Alias servi par la Function URL."
  type        = string
  default     = "live"
}

variable "runtime_arn" {
  description = "ARN du Runtime de l'agent : le seul que le BFF peut appeler."
  type        = string
}

variable "runtime_qualifier" {
  description = "Endpoint du Runtime appelé."
  type        = string
  default     = "live"
}

variable "permissions_boundary_arn" {
  description = "Limite de permissions du rôle (ADR-0060)."
  type        = string
}

variable "guardrail" {
  description = "Filtre d'attaques de prompt appliqué à la question (C2, ADR-0096) : identifiant, version publiée, mode (detect ou block) et ressources de bedrock:ApplyGuardrail ; null : pas de filtre."
  type = object({
    id            = string
    version       = string
    mode          = string
    resource_arns = list(string)
  })
  default = null

  validation {
    condition     = var.guardrail == null || contains(["detect", "block"], try(var.guardrail.mode, ""))
    error_message = "mode : detect ou block."
  }
}
