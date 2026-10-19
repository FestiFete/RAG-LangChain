provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = var.project
      Environment = "shared"
      Component   = "registry"
      ManagedBy   = "terraform"
      Repository  = "github.com/FestiFete/RAG-LangChain"
    }
  }
}
