"""Réglages de l'application, lus dans les variables d'environnement (préfixe RAG_).

Aucun nom de modèle, de région ou de ressource n'est codé ailleurs : changer d'environnement
(local, dev, prod) revient à changer des variables, jamais le code (principe « 12-factor »).

Exemples :
    RAG_MODEL_PROVIDER=bedrock RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 \\
    RAG_EMBEDDING_MODEL=amazon.titan-embed-text-v2:0 python -m rag_app.ingest
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RAG_",
        env_file=".env",
        extra="ignore",  # le fichier .env contient aussi les clés LangFuse
        protected_namespaces=(),  # autorise les champs nommés « model_… »
    )

    # --- Modèles (ADR-0022, ADR-0034) ---
    model_provider: Literal["ollama", "bedrock"] = "ollama"
    llm_model: str = "qwen3:8b"
    # Profil d'inférence d'APPLICATION (C1b, ADR-0094) : llm_model est alors son ARN, étiqueté pour la facturation, et
    # llm_base_model le modèle qu'il enveloppe (ex. eu.anthropic.claude-haiku-4-5-20251001-v1:0). LangChain en déduit
    # le fournisseur et les capacités du modèle, sans appeler GetInferenceProfile au démarrage.
    llm_base_model: str | None = None
    embedding_model: str = "bge-m3"
    temperature: float = 0.0
    max_output_tokens: int = 800  # toujours explicite : sur Bedrock, une valeur absente réserve le maximum du modèle

    # --- AWS ---
    aws_region: str = "eu-west-3"
    aws_profile: str | None = None  # en local seulement ; sur Lambda, ce sont les droits du rôle
    # Délais et nouvelles tentatives de TOUS les appels AWS (Bedrock, S3 Vectors) : explicites, et bornés pour tenir
    # dans les 30 s de la Lambda (ADR-0064). Par défaut, botocore attendrait 60 s par appel, en mode « legacy ».
    aws_connect_timeout_s: int = 3
    aws_read_timeout_s: int = 10
    aws_max_attempts: int = 2  # tentative initiale comprise : une seule nouvelle tentative, avec attente exponentielle

    # --- Base vectorielle (ADR-0023) ---
    vector_store: Literal["chroma", "s3vectors"] = "chroma"
    chroma_dir: str = "chroma_db"
    collection: str = "constitution_articles"
    s3_vector_bucket: str | None = None
    s3_vector_index: str = "constitution-articles"

    # --- Outils de l'agent (P8.5a) : la base locale, ou la Gateway AgentCore par MCP ---
    tools_source: Literal["local", "gateway"] = "local"
    gateway_url: str | None = None  # /rag/<env>/gateway/gateway-url
    # En local seulement : le rôle à endosser pour appeler la Gateway, qui refuse l'administrateur (ADR-0075).
    # Sur le Runtime, l'identité est celle de son rôle (rag-<env>-runtime).
    gateway_role_arn: str | None = None

    # --- Mémoire courte de la conversation (P8.7, ADR-0084) : AgentCore Memory, Runtime seulement ---
    memory_id: str | None = None  # /rag/<env>/agent/memory-id ; absent : pas de mémoire (Lambda, tests)
    memory_window_s: int = 3600  # l'agent ne relit que la dernière heure de la session
    memory_max_turns: int = 5  # au plus 5 échanges relus

    # --- Corpus ---
    pdf_path: str = "data/constitution.pdf"
    # Extraits enrichis (E2, ADR-0101) : fichier versionné des contextes (rag_app.contexts). Défini, l'ingestion
    # calcule le vecteur de « contexte + extrait » mais stocke le texte EXACT ; absent, le vecteur de l'extrait seul.
    chunk_contexts: str | None = None

    # --- Comportement et limites (défense en profondeur, couche 4 — ADR-0026) ---
    retrieval_k: int = 4
    max_question_chars: int = 500
    max_graph_steps: int = 10  # garde-fou de LangGraph (recursion_limit) : borne les allers-retours agent ↔ outils
    # Appels d'outils SIMULTANÉS d'un même tour (ToolNode les exécute en parallèle) : au plus le plafond de la Lambda
    # d'outils par question en cours, sinon le dernier appel est refusé (429) et la question finit en 503 (PERF-F9).
    max_tool_concurrency: int = 2



@lru_cache
def get_settings() -> Settings:
    """Réglages chargés une seule fois par processus (une fois par démarrage à froid)."""
    return Settings()
