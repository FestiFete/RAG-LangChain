# Les identifiants ne sont JAMAIS écrits ici : en local, le profil SSO (AWS_PROFILE=rag-dev) ;
# en CI, un rôle obtenu par OIDC (P6).
provider "aws" {
  region = var.region

  # Étiquettes appliquées à toutes les ressources : attribution des coûts, inventaire (pilier coûts)
  default_tags {
    tags = {
      Project     = var.project
      Environment = "shared"
      Component   = "terraform-state"
      ManagedBy   = "terraform"
      Repository  = "github.com/FestiFete/RAG-LangChain"
    }
  }
}
