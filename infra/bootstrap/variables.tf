variable "project" {
  description = "Nom court du projet, utilisé dans les noms et les étiquettes."
  type        = string
  default     = "rag"
}

variable "region" {
  description = "Région AWS du bucket d'état (ADR-0030)."
  type        = string
  default     = "eu-west-3"
}

variable "noncurrent_version_retention_days" {
  description = "Durée de conservation des anciennes versions de l'état (récupération après erreur)."
  type        = number
  default     = 90
}
