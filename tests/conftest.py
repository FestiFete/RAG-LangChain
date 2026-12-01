"""Doublures de test : une base d'articles et un LLM factices (aucun appel réseau)."""

import pytest
from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from rag_app.config import Settings


def make_doc(article: str, page: int, alineas: str, text: str = "…") -> Document:
    return Document(page_content=f"ARTICLE {article}\n{text}", metadata={
        "article": article, "page": page, "pages": str(page), "alineas": alineas, "texte": "Constitution de 1958"})


class FakeStore:
    """Base d'articles en mémoire qui enregistre les appels reçus."""

    def __init__(self, articles: dict[str, list[Document]]):
        self.articles = articles
        self.calls: list[tuple[str, str]] = []

    def search(self, query: str, k: int) -> list[Document]:
        self.calls.append(("search", query))
        return [docs[0] for docs in self.articles.values()][:k]

    def get_article(self, number: str) -> list[Document]:
        self.calls.append(("get_article", number))
        from rag_app.store import candidate_numbers
        for candidate in candidate_numbers(number):
            if candidate in self.articles:
                return self.articles[candidate]
        return []


class FakeChatModel(BaseChatModel):
    """LLM factice : répond toujours la même chose, sans demander d'outil."""

    reply: str = "Réponse de test (page 16)."

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.reply))])

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None)  # valeurs par défaut, sans lire le .env du poste
