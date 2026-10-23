# Versions minimales : la version exacte est fixée par chaque racine (versions.tf et verrou).
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.69"
    }
    archive = {
      source  = "hashicorp/archive"
      version = ">= 2.8"
    }
  }
}
