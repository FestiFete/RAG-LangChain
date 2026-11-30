variable "function_name" {
  description = "Nom de la fonction Lambda (aussi nom du rôle IAM et du groupe de journaux)."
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
  default     = "rag_tools"
}

variable "runtime" {
  description = "Runtime Lambda (fournit boto3)."
  type        = string
  default     = "python3.13"
}

variable "memory_size" {
  description = "Mémoire, en Mo (aussi la part de processeur) : les outils ne font que des appels réseau."
  type        = number
  default     = 256
}

variable "timeout" {
  description = "Délai maximal, en secondes : au-delà des délais des clients AWS (3 s + 10 s, 2 tentatives)."
  type        = number
  default     = 30
}

variable "reserved_concurrency" {
  description = "Exécutions réservées et plafonnées ; null : pas de réservation."
  type        = number
  default     = null
}

variable "log_retention_days" {
  description = "Conservation des journaux, en jours."
  type        = number
  default     = 14
}

variable "permissions_boundary_arn" {
  description = "Limite de permissions du rôle (ADR-0060)."
  type        = string
}

variable "vector_index_arn" {
  description = "Index S3 Vectors lu par les outils (lecture seule)."
  type        = string
}

variable "embedding_inference_profile_arns" {
  description = "Profils d'inférence du modèle d'embedding : le profil d'application étiqueté et le profil système eu.… qu'il enveloppe."
  type        = list(string)
}

variable "embedding_foundation_model_arn" {
  description = "Modèle de fondation derrière le profil (ARN avec région eu-*)."
  type        = string
}

variable "environment_variables" {
  description = "Configuration de la fonction (sans secret)."
  type        = map(string)
  default     = {}
}
