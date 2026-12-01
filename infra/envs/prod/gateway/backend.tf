# Une clé d'état par couche et par environnement : modifier « gateway » ne peut pas toucher « app ».
terraform {
  backend "s3" {
    bucket       = "rag-tfstate-069295248429-eu-west-3"
    key          = "prod/gateway/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}
