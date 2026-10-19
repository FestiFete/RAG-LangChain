"""(Ré)indexation du corpus dans la base configurée.

Usage :
    uv run python -m rag_app.ingest                                   # Chroma + Ollama (local)
    RAG_MODEL_PROVIDER=bedrock RAG_EMBEDDING_MODEL=amazon.titan-embed-text-v2:0 \\
    RAG_COLLECTION=constitution_articles_titan uv run python -m rag_app.ingest
"""

from rag_app.chunking import load_articles
from rag_app.config import Settings, get_settings
from rag_app.providers import build_embeddings


def ingest(settings: Settings) -> int:
    chunks = load_articles(settings.pdf_path)
    if settings.vector_store != "chroma":
        raise NotImplementedError("S3 Vectors : implémenté en phase P2 (ADR-0023)")

    from langchain_chroma import Chroma

    # On vide UNIQUEMENT la collection visée (jamais tout le dossier chroma_db/).
    Chroma(collection_name=settings.collection, persist_directory=settings.chroma_dir).delete_collection()
    store = Chroma.from_documents(
        documents=chunks,
        embedding=build_embeddings(settings),
        collection_name=settings.collection,
        persist_directory=settings.chroma_dir,
        collection_metadata={"hnsw:space": "cosine"},
    )
    return store._collection.count()


if __name__ == "__main__":
    settings = get_settings()
    count = ingest(settings)
    print(f"{count} chunks indexés — fournisseur {settings.model_provider}, "
          f"embeddings {settings.embedding_model}, collection {settings.collection}")
