variable "function_name" {
  description = "Nom de la fonction Lambda (aussi nom du rôle IAM et du groupe de journaux)."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9-_]{1,64}$", var.function_name))
    error_message = "1 à 64 caractères : lettres, chiffres, tirets et soulignés."
  }
}

variable "image_uri" {
  description = "Image de conteneur, désignée par EMPREINTE (<dépôt>@sha256:…) : ce qui est déployé ne peut pas changer."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com/.+@sha256:[0-9a-f]{64}$", var.image_uri))
    error_message = "Adresse ECR suivie de @sha256:<empreinte> (pas d'étiquette)."
  }
}

variable "architecture" {
  description = "Architecture du processeur (ADR-0045 : arm64, Graviton)."
  type        = string
  default     = "arm64"

  validation {
    condition     = contains(["arm64", "x86_64"], var.architecture)
    error_message = "arm64 ou x86_64."
  }
}

variable "memory_size" {
  description = "Mémoire en Mo ; la puissance de calcul allouée est proportionnelle."
  type        = number
  default     = 1024
}

variable "timeout" {
  description = "Durée maximale d'une invocation, en secondes (CloudFront attend l'origine 30 s par défaut)."
  type        = number
  default     = 30

  validation {
    condition     = var.timeout >= 1 && var.timeout <= 60
    error_message = "Entre 1 et 60 s : au-delà, CloudFront aurait abandonné la requête."
  }
}

variable "reserved_concurrency" {
  description = "Exécutions simultanées réservées ET plafond (défense en profondeur, couche 3). null = pas de réservation (ADR-0043)."
  type        = number
  default     = null

  validation {
    condition     = var.reserved_concurrency == null || try(var.reserved_concurrency >= 1, false)
    error_message = "null ou un entier ≥ 1 (0 bloquerait toute invocation)."
  }
}

variable "environment_variables" {
  description = "Variables d'environnement de la fonction (configuration RAG_*, ADR-0034). Aucun secret : elles sont lisibles dans la console."
  type        = map(string)
  default     = {}
}

variable "log_retention_days" {
  description = "Conservation des journaux, en jours."
  type        = number
  default     = 30
}

variable "bedrock_inference_profile_arns" {
  description = "Profils d'inférence Bedrock que la fonction peut appeler (ex. eu.anthropic.claude-haiku-4-5…)."
  type        = list(string)
}

variable "bedrock_foundation_model_arns" {
  description = "Modèles de fondation derrière ces profils, motifs de région inclus (ex. arn:aws:bedrock:eu-*::foundation-model/…)."
  type        = list(string)
}

variable "vector_index_arn" {
  description = "ARN de l'index S3 Vectors interrogé par la fonction (lecture seule)."
  type        = string
}

variable "readable_ssm_parameter_arns" {
  description = "Paramètres SSM (ex. clés LangFuse en SecureString) que la fonction peut lire au démarrage. Vide = aucun."
  type        = list(string)
  default     = []
}

variable "permissions_boundary_arn" {
  description = "Limite de permissions du rôle d'exécution (null : aucune). La CI refuse de gérer un rôle du projet sans elle (ADR-0060)."
  type        = string
  default     = null
}

variable "alias_name" {
  description = "Alias servi par la Function URL (ADR-0065)."
  type        = string
  default     = "live"
}
