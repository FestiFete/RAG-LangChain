# Un module déclare une version MINIMALE des fournisseurs (la version exacte est figée par l'appelant).
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.69"
    }
    time = {
      source  = "hashicorp/time"
      version = ">= 0.13"
    }
  }
}
