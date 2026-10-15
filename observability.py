"""V4 — Observabilité avec LangFuse : brancher le traçage sur nos chaînes et graphes.

Principe : LangChain et LangGraph émettent des événements (« callbacks ») à chaque étape
(début/fin d'un nœud, d'un appel LLM, d'un outil, d'un retriever...). Le CallbackHandler de LangFuse
les écoute et les envoie à LangFuse sous forme de TRACE : un arbre d'étapes avec entrées, sorties et durées.

Les clés sont lues dans le fichier .env (jamais commité) : LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL.
"""

from dotenv import load_dotenv
from langfuse import get_client
from langfuse.langchain import CallbackHandler

load_dotenv()  # charge .env dans les variables d'environnement


def tracing_config(name: str, tags: list[str] | None = None, session_id: str | None = None) -> dict:
    """Config LangChain à passer à .invoke()/.stream() pour tracer l'exécution dans LangFuse."""
    metadata = {"langfuse_trace_name": name}
    if session_id:
        metadata["langfuse_session_id"] = session_id  # regroupe plusieurs traces (ex. une campagne d'évaluation)
    return {"callbacks": [CallbackHandler()], "tags": tags or [], "metadata": metadata}


def flush() -> None:
    """Les traces partent en arrière-plan, par lots : à appeler avant la fin du script pour ne rien perdre."""
    get_client().flush()


def check_connection() -> bool:
    """Vérifie que les clés sont valides et que LangFuse est joignable."""
    try:
        return get_client().auth_check()
    except Exception as error:  # clés invalides (401), mauvaise région, pas de réseau...
        print(f"LangFuse : {type(error).__name__} — {getattr(error, 'body', error)}")
        return False
