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

variable "embedding_model" {
  description = "Modèle d'embedding pour lequel l'index est construit (ADR-0037)."
  type        = string
  default     = "eu.cohere.embed-v4:0"
}

variable "embedding_dimension" {
  description = "Dimension produite par le modèle d'embedding (Cohere Embed v4 : 1536)."
  type        = number
  default     = 1536
}
