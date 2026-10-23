variable "name" {
  description = "Nom du Runtime (lettres, chiffres et « _ », 48 au plus). Préfixe de son identifiant et de ses journaux."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z][a-zA-Z0-9_]{0,47}$", var.name))
    error_message = "Lettres, chiffres et « _ », 48 caractères au plus, en commençant par une lettre (format imposé par AgentCore)."
  }
}

variable "description" {
  description = "Description du Runtime."
  type        = string
  default     = null
}

variable "role_name" {
  description = "Nom du rôle d'exécution. Doit être celui que la Gateway accepte d'avance (ADR-0075)."
  type        = string
}

variable "image_uri" {
  description = "Image du conteneur, par empreinte (<dépôt>@sha256:…), ARM64."
  type        = string

  validation {
    condition     = can(regex("@sha256:[0-9a-f]{64}$", var.image_uri))
    error_message = "Une image désignée par EMPREINTE (…@sha256:…), jamais par étiquette."
  }
}

variable "repository_arn" {
  description = "ARN du dépôt ECR : le seul que le rôle peut lire."
  type        = string
}

variable "gateway_arn" {
  description = "ARN de la Gateway d'outils : la seule que le rôle peut appeler."
  type        = string
}

variable "bedrock_inference_profile_arns" {
  description = "Profils d'inférence (eu.…) que l'agent peut appeler."
  type        = list(string)
}

variable "bedrock_foundation_model_arns" {
  description = "Modèles derrière ces profils (eu-*), appelables seulement PAR un profil."
  type        = list(string)
}

variable "environment_variables" {
  description = "Configuration du paquet (rag_app.config, préfixe RAG_)."
  type        = map(string)
  default     = {}
}

variable "idle_session_timeout_s" {
  description = "Arrêt d'une session inactive, en secondes (60 à 28 800 ; 900 par défaut chez AWS)."
  type        = number
  default     = 300
}

variable "max_lifetime_s" {
  description = "Durée de vie maximale d'une session, en secondes (60 à 28 800 ; au moins le délai d'inactivité)."
  type        = number
  default     = 3600
}

variable "endpoint_name" {
  description = "Nom de l'endpoint servi au public."
  type        = string
  default     = "live"
}

variable "endpoint_version" {
  description = "Version servie par l'endpoint ; null : la dernière (retour arrière : une version précédente, ex. « 3 »)."
  type        = string
  default     = null
}

variable "permissions_boundary_arn" {
  description = "Limite de permissions du rôle (ADR-0060)."
  type        = string
}

variable "allowed_invoker_arns" {
  description = "ARN des SEULS rôles autorisés à appeler le Runtime (aws:PrincipalArn) ; ils peuvent ne pas exister encore. Tous les autres sont refusés, administrateur compris."
  type        = list(string)

  validation {
    condition     = length(var.allowed_invoker_arns) > 0 && alltrue([for a in var.allowed_invoker_arns : can(regex("^arn:aws:iam::[0-9]{12}:role/", a))])
    error_message = "Au moins un ARN de rôle IAM (arn:aws:iam::<compte>:role/…) : sans liste, personne ne pourrait appeler."
  }
}

variable "memory_arn" {
  description = "ARN de la mémoire de la conversation (AgentCore Memory) ; null : pas de mémoire."
  type        = string
  default     = null
}

variable "log_retention_days" {
  description = "Conservation des journaux du Runtime (sortie du conteneur, journaux OTLP), en jours."
  type        = number
  default     = 14
}
