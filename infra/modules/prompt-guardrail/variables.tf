variable "name" {
  description = "Nom du guardrail."
  type        = string
}

variable "tier" {
  description = "Niveau du filtre : CLASSIC (anglais, français, espagnol ; sans profil) ou STANDARD (60+ langues ; profil inter-régions)."
  type        = string
  default     = "STANDARD"

  validation {
    condition     = contains(["CLASSIC", "STANDARD"], var.tier)
    error_message = "CLASSIC ou STANDARD."
  }
}

variable "mode" {
  description = "detect : signaler sans bloquer ; block : bloquer la question."
  type        = string
  default     = "detect"

  validation {
    condition     = contains(["detect", "block"], var.mode)
    error_message = "detect ou block."
  }
}

variable "strength" {
  description = "Sensibilité du filtre : LOW, MEDIUM ou HIGH (plus haut : plus de détections, plus de faux positifs)."
  type        = string
  default     = "HIGH"

  validation {
    condition     = contains(["LOW", "MEDIUM", "HIGH"], var.strength)
    error_message = "LOW, MEDIUM ou HIGH."
  }
}

variable "profile_id" {
  description = "Profil inter-régions du niveau STANDARD."
  type        = string
  default     = "eu.guardrail.v1:0"
}

variable "profile_destination_regions" {
  description = "Régions de destination du profil depuis la région source (documentation AWS, « Supported Regions for cross-Region guardrail inference »)."
  type        = list(string)
  default     = ["eu-central-1", "eu-west-1", "eu-west-3", "eu-north-1"]
}
