# Une clé d'état par couche et par environnement : modifier « agent » ne peut pas toucher « gateway ».
terraform {
  backend "s3" {
    bucket       = "rag-tfstate-069295248429-eu-west-3"
    key          = "prod/agent/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}
