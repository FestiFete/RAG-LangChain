# Une clé d'état par couche et par environnement : modifier « bff » ne peut pas toucher « agent ».
terraform {
  backend "s3" {
    bucket       = "rag-tfstate-069295248429-eu-west-3"
    key          = "prod/bff/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}
