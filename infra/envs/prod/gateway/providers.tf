provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = var.project
      Environment = var.environment
      Component   = "gateway"
      ManagedBy   = "terraform"
      Repository  = "github.com/FestiFete/RAG-LangChain"
    }
  }
}
