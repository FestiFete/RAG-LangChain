"""Réglages partagés par ingest.py et query.py.

Les deux scripts DOIVENT utiliser le même modèle d'embedding : des vecteurs
produits par deux modèles différents ne sont pas comparables.
"""

PDF_PATH = "data/constitution.pdf"

# Découpage
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# Modèles Ollama (locaux)
EMBEDDING_MODEL = "bge-m3"
LLM_MODEL = "qwen3:8b"

# Base vectorielle
CHROMA_DIR = "chroma_db"
COLLECTION_NAME = "constitution"
COLLECTION_ARTICLES = "constitution_articles"  # piste 1 : découpage structurel (article_loader.py)

# Recherche : nombre de chunks récupérés par question.
# k = 1 : meilleur score mesuré par evaluate.py (moins de bruit pour le LLM), cf. APPRENTISSAGE.md section 7.
K = 1

# V3 et V3 bis : la collection utilisée (piste 1.3 : le découpage par article, qui permet le filtre par métadonnée)
AGENTIC_COLLECTION = COLLECTION_ARTICLES

# V3 (RAG correctif) : le correcteur élimine le bruit, on peut donc récupérer plus de chunks.
K_AGENTIC = 4
MAX_REWRITES = 2  # garde-fou : nombre maximal de reformulations avant d'abandonner
