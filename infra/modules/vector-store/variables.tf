variable "bucket_name" {
  description = "Nom du bucket de vecteurs (unique dans le compte et la région)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "3 à 63 caractères : minuscules, chiffres et tirets, sans tiret au début ni à la fin."
  }
}

variable "index_name" {
  description = "Nom de l'index de vecteurs."
  type        = string
}

variable "dimension" {
  description = "Dimension des vecteurs : doit correspondre EXACTEMENT au modèle d'embedding (non modifiable après création)."
  type        = number

  validation {
    condition     = var.dimension >= 1 && var.dimension <= 4096 && floor(var.dimension) == var.dimension
    error_message = "La dimension doit être un entier entre 1 et 4096."
  }
}

variable "distance_metric" {
  description = "Métrique de distance (non modifiable après création)."
  type        = string
  default     = "cosine"

  validation {
    condition     = contains(["cosine", "euclidean"], var.distance_metric)
    error_message = "Valeurs possibles : cosine, euclidean."
  }
}

variable "non_filterable_metadata_keys" {
  description = "Métadonnées stockées mais non filtrables (texte du chunk, informations d'affichage)."
  type        = list(string)
  default     = []
}

variable "force_destroy" {
  description = "Autoriser la suppression du bucket même s'il contient des vecteurs (à réserver aux environnements jetables)."
  type        = bool
  default     = false
}
