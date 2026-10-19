"""Accès aux articles : recherche sémantique et recherche exacte par numéro.

L'agent ne dépend que de l'interface `ArticleStore` : la base concrète (Chroma en local,
S3 Vectors en production — ADR-0023) est choisie par la configuration.
"""

import re
from typing import Protocol

from langchain_core.documents import Document

from rag_app.chunking import CONSTITUTION
from rag_app.config import Settings
from rag_app.providers import build_embeddings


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
                docs = [Document(page_content=t, metadata=m) for t, m in zip(found["documents"], found["metadatas"])]
                return sort_by_alinea(docs)
        return []


def build_store(settings: Settings) -> ArticleStore:
    if settings.vector_store == "chroma":
        return ChromaArticleStore(settings)
    raise NotImplementedError("S3 Vectors : implémenté en phase P2 (ADR-0023)")
