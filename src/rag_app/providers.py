"""Fabrique des modèles : le seul endroit qui sait quel fournisseur est utilisé (ADR-0034).

Les imports sont faits à l'intérieur des fonctions : l'image Lambda (Bedrock) n'a pas besoin
du paquet Ollama, et inversement.
"""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from rag_app.config import Settings


def aws_client_config(settings: Settings):
    """Réglage commun des clients AWS : délais courts, nouvelles tentatives en mode « standard » (attente
    exponentielle avec gigue), nombre de tentatives borné. Un appel bloqué échoue vite au lieu d'occuper la seule
    exécution réservée jusqu'au délai de la Lambda (ADR-0064)."""
    from botocore.config import Config

    return Config(
        connect_timeout=settings.aws_connect_timeout_s,
        read_timeout=settings.aws_read_timeout_s,
        retries={"mode": "standard", "total_max_attempts": settings.aws_max_attempts},
    )


def build_chat_model(settings: Settings) -> BaseChatModel:
    if settings.model_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=settings.llm_model,
            temperature=settings.temperature,
            reasoning=False,  # mode « réflexion » de Qwen3 désactivé (~6 s de plus par réponse)
            num_predict=settings.max_output_tokens,
        )

    from langchain_aws import ChatBedrockConverse

    return ChatBedrockConverse(
        model_id=settings.llm_model,  # ex. un profil d'inférence UE : eu.anthropic.claude-haiku-4-5-20251001-v1:0
        **application_profile(settings),
        region_name=settings.aws_region,
        credentials_profile_name=settings.aws_profile,
        temperature=settings.temperature,
        max_tokens=settings.max_output_tokens,
        config=aws_client_config(settings),
    )


def application_profile(settings: Settings) -> dict:
    """Un ARN (profil d'inférence d'application, ADR-0094) ne dit pas quel modèle il sert : on le dit à LangChain."""
    if not settings.llm_model.startswith("arn:"):
        return {}
    if not settings.llm_base_model:
        raise ValueError("RAG_LLM_MODEL est un ARN : RAG_LLM_BASE_MODEL doit nommer le modèle qu'il enveloppe.")
    from langchain_aws.chat_models.bedrock_converse import parse_model_provider

    return {"base_model_id": settings.llm_base_model, "provider": parse_model_provider(settings.llm_base_model)}


def build_embeddings(settings: Settings) -> Embeddings:
    if settings.model_provider == "ollama":
        from langchain_ollama import OllamaEmbeddings

        return OllamaEmbeddings(model=settings.embedding_model)

    from langchain_aws import BedrockEmbeddings

    return BedrockEmbeddings(
        model_id=settings.embedding_model,  # ex. amazon.titan-embed-text-v2:0 ou cohere.embed-multilingual-v3
        region_name=settings.aws_region,
        credentials_profile_name=settings.aws_profile,
        normalize=True,  # vecteurs de norme 1 : similarité cosinus = produit scalaire
        config=aws_client_config(settings),
    )
