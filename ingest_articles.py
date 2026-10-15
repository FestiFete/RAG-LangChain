"""Piste 1.1 — Indexer le découpage structurel (un chunk par article) dans une collection Chroma dédiée.

La collection d'origine ("constitution", découpage tous les 1000 caractères) est conservée :
on peut ainsi comparer les deux découpages.

Usage :
    uv run python ingest_articles.py
"""

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from article_loader import load_articles
from config import CHROMA_DIR, COLLECTION_ARTICLES, EMBEDDING_MODEL

chunks = load_articles()
print(f"{len(chunks)} chunks structurels")

# Vider UNIQUEMENT cette collection (ingest.py, lui, supprime tout le dossier chroma_db/).
Chroma(collection_name=COLLECTION_ARTICLES, persist_directory=CHROMA_DIR).delete_collection()

vector_store = Chroma.from_documents(
    documents=chunks,
    embedding=OllamaEmbeddings(model=EMBEDDING_MODEL),
    collection_name=COLLECTION_ARTICLES,
    persist_directory=CHROMA_DIR,
    collection_metadata={"hnsw:space": "cosine"},
)
print(f"{vector_store._collection.count()} chunks indexés dans la collection '{COLLECTION_ARTICLES}'")
