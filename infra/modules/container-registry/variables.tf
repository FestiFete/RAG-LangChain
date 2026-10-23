variable "repository_name" {
  description = "Nom du dépôt d'images (unique dans le compte et la région)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]+([._/-][a-z0-9]+)*$", var.repository_name)) && length(var.repository_name) <= 256
    error_message = "Minuscules et chiffres, séparés par « . », « _ », « - » ou « / » ; 256 caractères au plus."
  }
}

variable "max_image_count" {
  description = "Nombre d'images conservées ; les plus anciennes au-delà sont supprimées automatiquement."
  type        = number
  default     = 10

  validation {
    condition     = var.max_image_count >= 3 && floor(var.max_image_count) == var.max_image_count
    error_message = "Entier ≥ 3 : il faut garder au moins l'image en dev, celle en prod et une image de retour arrière."
  }
}

variable "untagged_expiry_days" {
  description = "Délai (jours) avant suppression des images sans étiquette (couches orphelines d'une construction)."
  type        = number
  default     = 1
}

variable "lambda_source_arn_patterns" {
  description = "Motifs d'ARN des fonctions Lambda autorisées à télécharger les images (ex. arn:aws:lambda:eu-west-3:123456789012:function:rag-*). Vide : pas de politique de dépôt (un Runtime AgentCore tire l'image avec son propre rôle, ADR-0080)."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for p in var.lambda_source_arn_patterns : startswith(p, "arn:aws:lambda:")])
    error_message = "Chaque motif commence par « arn:aws:lambda: »."
  }
}

variable "force_delete" {
  description = "Autoriser la suppression du dépôt même s'il contient des images (à réserver aux essais)."
  type        = bool
  default     = false
}
