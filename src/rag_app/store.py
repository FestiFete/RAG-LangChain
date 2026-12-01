"""Accès aux articles : recherche sémantique et recherche exacte par numéro.

L'agent ne dépend que de l'interface `ArticleStore` : la base concrète (Chroma en local,
S3 Vectors en production — ADR-0023) est choisie par la configuration.
"""

import re
from typing import Protocol

from langchain_core.documents import Document

from rag_app.chunking import CONSTITUTION
from rag_app.config import Settings
from rag_app.providers import aws_client_config, build_embeddings


class ArticleStore(Protocol):
    def search(self, query: str, k: int) -> list[Document]: ...

    def get_article(self, number: str) -> list[Document]: ...


def normalize_article_number(number: str) -> str:
    """« Premier », « 1er » → « 1 » ; espaces supprimés ; minuscules."""
    number = number.strip().lower().replace(" ", "")
    return "1" if number in {"premier", "1er"} else number


def candidate_numbers(number: str) -> list[str]:
    """Numéros à essayer, du plus précis au plus large.

    « 49-3 » ou « 49.3 » désignent souvent l'alinéa 3 de l'article 49 : si « 49-3 » n'existe pas,
    on essaie « 49 ». Un article réel comme « 34-1 » est trouvé dès le premier essai.
    """
    number = normalize_article_number(number)
    candidates = [number]
    if base := re.fullmatch(r"(\d+)[.\-]\d+", number):
        candidates.append(base.group(1))
    return candidates


def sort_by_alinea(docs: list[Document]) -> list[Document]:
    """Un article long est découpé en plusieurs chunks : on les remet dans l'ordre des alinéas."""
    return sorted(docs, key=lambda d: int(str(d.metadata["alineas"]).split("-")[0]))


class ChromaArticleStore:
    """Base locale (développement) : Chroma persisté sur disque."""

    def __init__(self, settings: Settings):
        from langchain_chroma import Chroma

        self._chroma = Chroma(
            collection_name=settings.collection,
            embedding_function=build_embeddings(settings),
            persist_directory=settings.chroma_dir,
        )

    def search(self, query: str, k: int) -> list[Document]:
        return self._chroma.similarity_search(query, k=k)

    def get_article(self, number: str) -> list[Document]:
        for candidate in candidate_numbers(number):
            found = self._chroma.get(
                where={"$and": [{"article": candidate}, {"texte": CONSTITUTION}]},  # pas la Charte !
                include=["documents", "metadatas"],
            )
            if found["documents"]:
                docs = [Document(page_content=t, metadata=m) for t, m in zip(found["documents"], found["metadatas"], strict=True)]
                return sort_by_alinea(docs)
        return []


def article_filter(number: str) -> dict:
    """Filtre de métadonnées au format natif de S3 Vectors : cet article, dans la Constitution (pas la Charte)."""
    return {"$and": [{"article": {"$eq": number}}, {"texte": {"$eq": CONSTITUTION}}]}


def vector_id(doc: Document) -> str:
    """Identifiant déterministe d'un chunk : ré-indexer MET À JOUR le vecteur au lieu de le dupliquer."""
    texte = re.sub(r"[^a-z0-9]+", "-", str(doc.metadata["texte"]).lower()).strip("-")
    return f"{texte}--article-{doc.metadata['article']}--alineas-{doc.metadata['alineas']}"


class S3VectorsArticleStore:
    """Base de production : Amazon S3 Vectors (ADR-0023). Le bucket et l'index sont créés par Terraform."""

    MAX_ARTICLE_CHUNKS = 10  # un article long tient en quelques chunks
    # S3 Vectors fait une recherche APPROXIMATIVE : avec topK=4, il renvoie parfois 2 ou 3 résultats
    # (4 résultats dans 82 % des requêtes mesurées). Demander 2× plus puis garder les k premiers → 100 %.
    OVERSAMPLING = 2

    def __init__(self, settings: Settings):
        from langchain_aws.vectorstores.s3_vectors import AmazonS3Vectors

        if not settings.s3_vector_bucket:
            raise ValueError("RAG_S3_VECTOR_BUCKET est obligatoire avec RAG_VECTOR_STORE=s3vectors.")
        self._store = AmazonS3Vectors(
            vector_bucket_name=settings.s3_vector_bucket,
            index_name=settings.s3_vector_index,
            embedding=build_embeddings(settings),
            region_name=settings.aws_region,
            credentials_profile_name=settings.aws_profile,
            page_content_metadata_key="_page_content",  # le texte est stocké en métadonnée non filtrable
            create_index_if_not_exist=False,  # l'index appartient à Terraform, jamais créé par le code
            config=aws_client_config(settings),
        )

    @property
    def vectorstore(self):
        return self._store

    def search(self, query: str, k: int) -> list[Document]:
        return self._store.similarity_search(query, k=k * self.OVERSAMPLING)[:k]

    def get_article(self, number: str) -> list[Document]:
        # S3 Vectors ne fait que des requêtes PAR VECTEUR : on cherche « ARTICLE N » en filtrant sur le numéro.
        for candidate in candidate_numbers(number):
            docs = self._store.similarity_search(
                f"ARTICLE {candidate}", k=self.MAX_ARTICLE_CHUNKS, filter=article_filter(candidate)
            )
            if docs:
                return sort_by_alinea(docs)
        return []


def build_store(settings: Settings) -> ArticleStore:
    if settings.vector_store == "chroma":
        return ChromaArticleStore(settings)
    return S3VectorsArticleStore(settings)
