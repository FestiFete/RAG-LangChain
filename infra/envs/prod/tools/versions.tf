# Versions figées : Terraform ≥ 1.10 pour le verrouillage natif de l'état dans S3 (use_lockfile).
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.69" # ≥ 6.69, < 7.0 : correctifs et nouveautés, jamais de rupture de version majeure
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.8" # construit le zip de la Lambda d'outils au moment du plan
    }
  }
}
