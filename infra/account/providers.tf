provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = var.project
      Environment = "account" # commun à tous les environnements
      Component   = "account"
      ManagedBy   = "terraform"
      Repository  = "github.com/FestiFete/RAG-LangChain"
    }
  }
}
