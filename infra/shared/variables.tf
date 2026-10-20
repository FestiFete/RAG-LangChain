variable "project" {
  description = "Nom court du projet (préfixe des noms et des chemins SSM)."
  type        = string
  default     = "rag"
}

variable "region" {
  description = "Région AWS (ADR-0030)."
  type        = string
  default     = "eu-west-3"
}

variable "max_image_count" {
  description = "Nombre d'images conservées dans le dépôt."
  type        = number
  default     = 10
}

variable "github_repository" {
  description = "Dépôt GitHub autorisé à utiliser les rôles de la CI (ADR-0056)."
  type        = string
  default     = "FestiFete/RAG-LangChain"
}
