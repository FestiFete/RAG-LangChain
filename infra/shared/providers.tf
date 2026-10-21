provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = var.project
      Environment = "shared"
      Component   = "shared"
      ManagedBy   = "terraform"
      Repository  = "github.com/FestiFete/RAG-LangChain"
    }
  }
}
