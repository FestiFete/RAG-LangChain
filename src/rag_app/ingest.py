"""(Ré)indexation du corpus dans la base configurée.

Usage :
    uv run python -m rag_app.ingest                                   # Chroma + Ollama (local)
    RAG_MODEL_PROVIDER=bedrock RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0 RAG_VECTOR_STORE=s3vectors \\
    RAG_S3_VECTOR_BUCKET=rag-dev-vectors uv run python -m rag_app.ingest   # S3 Vectors (production)
    RAG_MODEL_PROVIDER=bedrock RAG_EMBEDDING_MODEL=amazon.titan-embed-text-v2:0 \\
    RAG_COLLECTION=constitution_articles_titan uv run python -m rag_app.ingest
"""

from langchain_core.documents import Document

from rag_app.chunking import load_articles
from rag_app.config import Settings, get_settings
from rag_app.providers import build_embeddings
from rag_app.store import S3VectorsArticleStore, vector_id


def ingest(settings: Settings) -> int:
    chunks = load_articles(settings.pdf_path)
    if settings.vector_store == "s3vectors":
        return ingest_s3vectors(settings, chunks)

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


def ingest_s3vectors(settings: Settings, chunks: list[Document]) -> int:
    """Indexation idempotente dans S3 Vectors : mise à jour par identifiant, suppression des vecteurs obsolètes."""
    store = S3VectorsArticleStore(settings).vectorstore
    client = store.client
    bucket, index = settings.s3_vector_bucket, settings.s3_vector_index

    # Garde-fou : la dimension du modèle d'embedding doit être celle de l'index (fixée par Terraform).
    expected = client.get_index(vectorBucketName=bucket, indexName=index)["index"]["dimension"]
    produced = len(store.embeddings.embed_query("vérification de dimension"))
    if produced != expected:
        raise ValueError(f"Le modèle {settings.embedding_model} produit {produced} dimensions, l'index en attend {expected}.")

    ids = [vector_id(chunk) for chunk in chunks]
    if len(set(ids)) != len(ids):
        raise ValueError("Identifiants de vecteurs en double : vérifier le découpage.")
    store.add_documents(chunks, ids=ids)  # put_vectors : crée ou remplace

    existing = []
    for page in client.get_paginator("list_vectors").paginate(vectorBucketName=bucket, indexName=index):
        existing += [v["key"] for v in page.get("vectors", [])]
    obsolete = sorted(set(existing) - set(ids))
    if obsolete:
        store.delete(ids=obsolete)
    return len(ids)


if __name__ == "__main__":
    settings = get_settings()
    count = ingest(settings)
    target = f"{settings.s3_vector_bucket}/{settings.s3_vector_index}" if settings.vector_store == "s3vectors" else settings.collection
    print(f"{count} chunks indexés — fournisseur {settings.model_provider}, embeddings {settings.embedding_model}, cible {target}")
