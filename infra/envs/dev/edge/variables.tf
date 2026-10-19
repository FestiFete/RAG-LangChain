variable "project" {
  description = "Nom court du projet."
  type        = string
  default     = "rag"
}

variable "environment" {
  description = "Nom de l'environnement (préfixe des noms, étiquettes, chemins SSM)."
  type        = string
  default     = "dev"
}

variable "region" {
  description = "Région AWS (ADR-0030). CloudFront est mondial ; le bucket et la Lambda sont dans cette région."
  type        = string
  default     = "eu-west-3"
}
