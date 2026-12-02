"""Les extraits enrichis (E2, ADR-0101) : une ou deux phrases de contexte par extrait, en mots courants.

La recherche compare la question d'un visiteur au vecteur de chaque extrait. Un extrait court et juridique
(« Le Président de la République préside le conseil des ministres. ») est loin d'une question en mots courants
(« Qui dirige la réunion hebdomadaire du Gouvernement ? »). On calcule donc le vecteur de « contexte + extrait »,
le contexte étant écrit par le LLM avec les mots qu'un citoyen emploierait. L'agent, lui, ne reçoit que le texte
EXACT de la Constitution : le contexte ne sert qu'à retrouver l'extrait.

Mesure (banc E2, 50 questions difficiles, 2026-12-02) : Hit@4 46 → 49, Hit@1 35 → 45, MRR 0,81 → 0,94.

Les contextes sont générés UNE fois, puis versionnés (data/chunk_contexts.json) : relus en PR, et une
réindexation n'appelle pas le LLM. Ne sont générés que ceux qui manquent (extraits nouveaux ou modifiés).

    RAG_MODEL_PROVIDER=bedrock RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 \\
    AWS_PROFILE=rag-dev uv run python -m rag_app.contexts            # complète data/chunk_contexts.json
"""

import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel

from rag_app.store import vector_id

DEFAULT_PATH = "data/chunk_contexts.json"
PROMPT = (
    "Voici un extrait de la Constitution française de 1958.\n\n{extrait}\n\n"
    "En une ou deux phrases simples, dis de quoi parle cet extrait, avec les mots courants qu'un citoyen "
    "emploierait pour poser une question à ce sujet (sans citer le numéro de l'article). "
    "Réponds uniquement par ces phrases."
)


def load(path: str) -> dict[str, str]:
    file = Path(path)
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def save(path: str, contexts: dict[str, str]) -> None:
    """Trié par identifiant : un diff de PR ne montre que les contextes ajoutés ou changés."""
    Path(path).write_text(json.dumps(dict(sorted(contexts.items())), ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")


def missing(chunks: list[Document], contexts: dict[str, str]) -> list[str]:
    return [vector_id(chunk) for chunk in chunks if vector_id(chunk) not in contexts]


def embedding_text(chunk: Document, contexts: dict[str, str]) -> str:
    """Le texte dont on calcule le vecteur : le contexte, puis l'extrait tel quel."""
    return f"{contexts[vector_id(chunk)]}\n\n{chunk.page_content}"


def generate(chunks: list[Document], llm: BaseChatModel, contexts: dict[str, str]) -> dict[str, str]:
    """Complète les contextes manquants (température 0) ; renvoie le dictionnaire complet."""
    result = dict(contexts)
    for chunk in chunks:
        key = vector_id(chunk)
        if key not in result:
            reply = llm.invoke(PROMPT.format(extrait=chunk.page_content)).content
            text = reply if isinstance(reply, str) else "".join(b.get("text", "") for b in reply if isinstance(b, dict))
            result[key] = text.strip()
    return result


if __name__ == "__main__":
    from rag_app.chunking import load_articles
    from rag_app.config import get_settings
    from rag_app.providers import build_chat_model

    settings = get_settings()
    path = settings.chunk_contexts or DEFAULT_PATH
    chunks = load_articles(settings.pdf_path)
    before = load(path)
    after = generate(chunks, build_chat_model(settings), before)
    stale = sorted(set(after) - {vector_id(c) for c in chunks})  # extraits disparus du découpage
    for key in stale:
        del after[key]
    save(path, after)
    print(f"{len(after)} contextes dans {path} : {len(after) - len(before) + len(stale)} générés, {len(stale)} retirés")
