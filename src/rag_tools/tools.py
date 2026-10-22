"""Les deux outils de l'agent, sur l'index S3 Vectors construit par rag_app.ingest (P8.1, ADR-0072).

    get_article(number)          texte exact d'un article, lu PAR CLÉ (ListVectors puis GetVectors) : sans Bedrock
    search_constitution(query)   embedding de la question (Bedrock) puis recherche par similarité (QueryVectors)

Les clients AWS sont injectés : les tests passent des doublures, la Lambda passe les vrais clients.
Les arguments viennent d'un LLM : ils sont validés comme une entrée non fiable.
"""

import json
import math
import re
import time
from dataclasses import dataclass

# Préfixe des clés de la Constitution, tel que rag_app.store.vector_id le fabrique :
#   constitution-de-1958--article-49--alineas-1-4
CONSTITUTION_KEY_PREFIX = "constitution-de-1958--article-"
ARTICLE_NUMBER = re.compile(r"^\d{1,3}(?:[.\-]\d{1,2})?$")  # « 89 », « 34-1 », « 49.3 »
MAX_QUERY_CHARS = 500  # même limite que la question du visiteur (RAG_MAX_QUESTION_CHARS)
MAX_ARTICLE_CHUNKS = 10  # un article long tient en quelques chunks
KEYS_TTL_S = 300  # la liste des clés est gardée 5 min : une ré-indexation est visible au plus tard après ce délai
# S3 Vectors fait une recherche APPROXIMATIVE : demander 2× plus puis garder les k premiers (rag_app.store).
OVERSAMPLING = 2


class InvalidArguments(ValueError):
    """Arguments refusés : le message est renvoyé à l'agent, pour qu'il corrige son appel."""


def normalize_article_number(number: str) -> str:
    """« Premier », « 1er » → « 1 » ; espaces supprimés ; minuscules (même règle que rag_app.store)."""
    number = number.strip().lower().replace(" ", "")
    return "1" if number in {"premier", "1er"} else number


def candidate_numbers(number: str) -> list[str]:
    """Numéros à essayer, du plus précis au plus large : « 49-3 » (alinéa 3 de l'article 49), puis « 49 »."""
    candidates = [number]
    if base := re.fullmatch(r"(\d+)[.\-]\d+", number):
        candidates.append(base.group(1))
    return candidates


def validate_number(number) -> str:
    if not isinstance(number, str):
        raise InvalidArguments("« number » doit être une chaîne, par exemple '49' ou '34-1'.")
    normalized = normalize_article_number(number)
    if not ARTICLE_NUMBER.fullmatch(normalized):
        raise InvalidArguments(f"Numéro d'article invalide : '{number[:20]}'. Exemples : '1', '49', '34-1'.")
    return normalized


def validate_query(query) -> str:
    if not isinstance(query, str) or not query.strip():
        raise InvalidArguments("« query » doit être un texte non vide.")
    if len(query) > MAX_QUERY_CHARS:
        raise InvalidArguments(f"« query » dépasse {MAX_QUERY_CHARS} caractères.")
    return query.strip()


def first_alinea(key: str) -> int:
    """constitution-de-1958--article-49--alineas-1-4 → 1 (pour remettre les chunks dans l'ordre)."""
    return int(key.rsplit("--alineas-", 1)[1].split("-")[0])


def article_keys(keys: list[str], number: str) -> list[str]:
    """Les clés des chunks de CET article de la Constitution, dans l'ordre des alinéas.

    Le séparateur « --alineas- » fait partie du préfixe cherché : l'article 4 ne capture pas le 49.
    """
    prefix = f"{CONSTITUTION_KEY_PREFIX}{number}--alineas-"
    return sorted((k for k in keys if k.startswith(prefix)), key=first_alinea)


def passage(metadata: dict, **extra) -> dict:
    """Un extrait renvoyé à l'agent : le texte et de quoi le citer (texte, article, alinéas, pages)."""
    return {
        "text": metadata.get("_page_content", ""),
        **{k: metadata.get(k) for k in ("texte", "article", "alineas", "page", "pages")},
        **extra,
    }


def normalize(vector: list[float]) -> list[float]:
    """Norme 1, comme à l'ingestion (BedrockEmbeddings(normalize=True)) : cosinus = produit scalaire."""
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector]


@dataclass
class VectorIndex:
    bucket: str
    index: str


class Tools:
    """Les outils, sur un index précis. Une instance par environnement d'exécution Lambda."""

    def __init__(self, s3vectors, bedrock, index: VectorIndex, embedding_model: str, k: int = 4, clock=time.monotonic):
        self._s3v, self._bedrock, self._index = s3vectors, bedrock, index
        self._embedding_model, self._k, self._clock = embedding_model, k, clock
        self._keys: list[str] | None = None
        self._keys_at = 0.0

    # --- get_article : lecture déterministe, sans Bedrock -------------------------------------------------
    def keys(self) -> list[str]:
        """Toutes les clés de l'index (sans vecteurs ni métadonnées : quelques Kio), gardées KEYS_TTL_S secondes."""
        if self._keys is None or self._clock() - self._keys_at > KEYS_TTL_S:
            keys, token = [], None
            while True:
                page = self._s3v.list_vectors(vectorBucketName=self._index.bucket, indexName=self._index.index,
                                              returnData=False, returnMetadata=False,
                                              **({"nextToken": token} if token else {}))
                keys += [v["key"] for v in page.get("vectors", [])]
                token = page.get("nextToken")
                if not token:
                    break
            self._keys, self._keys_at = keys, self._clock()
        return self._keys

    def get_article(self, number) -> dict:
        number = validate_number(number)
        for candidate in candidate_numbers(number):
            keys = article_keys(self.keys(), candidate)[:MAX_ARTICLE_CHUNKS]
            if keys:
                found = self._s3v.get_vectors(vectorBucketName=self._index.bucket, indexName=self._index.index,
                                              keys=keys, returnData=False, returnMetadata=True)["vectors"]
                by_key = {v["key"]: v.get("metadata", {}) for v in found}
                return {"passages": [passage(by_key[k]) for k in keys if k in by_key]}
        return {"passages": [], "message": f"Aucun article numéro '{number}'. Utilise search_constitution."}

    # --- search_constitution : embedding (Bedrock) puis recherche par similarité ---------------------------
    def embed_query(self, text: str) -> list[float]:
        """Même requête que BedrockEmbeddings.embed_query (Cohere : input_type « search_query »), même norme."""
        body = {"input_type": "search_query", "texts": [text.replace("\n", " ")]}
        response = self._bedrock.invoke_model(modelId=self._embedding_model, body=json.dumps(body),
                                              accept="application/json", contentType="application/json")
        embeddings = json.loads(response["body"].read())["embeddings"]
        vectors = embeddings["float"] if isinstance(embeddings, dict) else embeddings  # Embed v4 / v3
        return normalize(vectors[0])

    def search_constitution(self, query) -> dict:
        query = validate_query(query)
        found = self._s3v.query_vectors(vectorBucketName=self._index.bucket, indexName=self._index.index,
                                        topK=self._k * OVERSAMPLING, queryVector={"float32": self.embed_query(query)},
                                        returnMetadata=True, returnDistance=True)["vectors"][:self._k]
        return {"passages": [passage(v.get("metadata", {}), distance=round(v.get("distance", 0.0), 4)) for v in found]}


# Description des outils pour la Gateway (P8.2) : le LLM ne voit QUE ceci. Même mode d'emploi que rag_app.agent.
TOOL_SCHEMAS = [
    {
        "name": "search_constitution",
        "description": "Recherche dans la Constitution française de 1958 les passages dont le SENS est proche de la "
                       "requête. À utiliser pour une question sur un thème (ex. « qui vote les lois », « durée du "
                       "mandat présidentiel »).",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "La question ou le thème recherché."}},
                        "required": ["query"]},
    },
    {
        "name": "get_article",
        "description": "Renvoie le texte exact d'un article de la Constitution à partir de son numéro. À utiliser quand "
                       "la question cite un article précis. Exemples de numéro : '49', '34-1', '1'.",
        "inputSchema": {"type": "object", "properties": {"number": {"type": "string", "description": "Numéro de l'article."}},
                        "required": ["number"]},
    },
]
