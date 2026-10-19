# Après sa création, le bucket héberge aussi l'état du bootstrap lui-même (migré depuis l'état local
# avec `terraform init -migrate-state`). Plus rien ne dépend du poste de travail.
terraform {
  backend "s3" {
    bucket       = "rag-tfstate-069295248429-eu-west-3"
    key          = "bootstrap/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true # verrouillage natif S3 (fichier .tflock), sans DynamoDB
  }
}
