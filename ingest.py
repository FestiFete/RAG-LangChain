"""Phase 1 du RAG — Indexation : PDF → chunks → embeddings → Chroma (sur disque).

À lancer une fois (et à chaque changement de corpus, de découpage ou de modèle d'embedding).
"""

import shutil

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHROMA_DIR, CHUNK_OVERLAP, CHUNK_SIZE, COLLECTION_NAME, EMBEDDING_MODEL, PDF_PATH
from loader import load_pdf

# 1. Charger
pages = load_pdf(PDF_PATH)

# 2. Découper
splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True)
chunks = splitter.split_documents(pages)
print(f"{len(pages)} pages → {len(chunks)} chunks")

# 3. Repartir d'une base vide : sinon, relancer le script AJOUTERAIT les chunks une 2e fois (doublons).
shutil.rmtree(CHROMA_DIR, ignore_errors=True)

# 4. Vectoriser et stocker : Chroma appelle bge-m3 sur chaque chunk, puis écrit vecteurs + texte + metadata sur disque.
vector_store = Chroma.from_documents(
    documents=chunks,
    embedding=OllamaEmbeddings(model=EMBEDDING_MODEL),
    collection_name=COLLECTION_NAME,
    persist_directory=CHROMA_DIR,
    collection_metadata={"hnsw:space": "cosine"},  # distance cosinus (Chroma utilise la distance L2 par défaut)
)

print(f"{vector_store._collection.count()} chunks indexés dans {CHROMA_DIR}/")
