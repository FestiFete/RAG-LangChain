# Versions minimales : la version exacte est fixée par chaque racine (versions.tf et verrou).
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.69"
      # CloudFront est mondial : son WAF et le forfait se gèrent en us-east-1 (fournisseur passé par la racine).
      configuration_aliases = [aws.us_east_1]
    }
  }
}
