"""Fabrique des modèles : le seul endroit qui sait quel fournisseur est utilisé (ADR-0034).

Les imports sont faits à l'intérieur des fonctions : l'image Lambda (Bedrock) n'a pas besoin
du paquet Ollama, et inversement.
"""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from rag_app.config import Settings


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
        model_id=settings.llm_model,  # ex. un profil d'inférence UE : eu.anthropic.claude-haiku-5-5
        region_name=settings.aws_region,
        credentials_profile_name=settings.aws_profile,
        temperature=settings.temperature,
        max_tokens=settings.max_output_tokens,
    )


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
    )
