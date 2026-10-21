# Couche « shared » : ressources communes à tous les environnements (une seule image, promue de dev en prod).
terraform {
  backend "s3" {
    bucket       = "rag-tfstate-069295248429-eu-west-3"
    key          = "shared/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}
