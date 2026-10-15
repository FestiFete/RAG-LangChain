"""V4.1 — Tracer une question dans LangFuse, avec la version de RAG de son choix.

Usage :
    uv run python trace_demo.py agentic "Que dit le 49.3 ?"
    uv run python trace_demo.py tools   "Que dit le 49.3 ?"
    uv run python trace_demo.py v1      "Que dit le 49.3 ?"
"""

import sys

from observability import check_connection, flush, tracing_config

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in {"v1", "agentic", "tools"}:
        sys.exit(__doc__)
    version, question = sys.argv[1], " ".join(sys.argv[2:])

    if not check_connection():
        sys.exit("❌ Connexion à LangFuse impossible : vérifie les clés dans le fichier .env")

    config = tracing_config(name=f"rag-{version}", tags=[version])
    if version == "v1":
        from query import rag_chain

        print(rag_chain.invoke(question, config))
    elif version == "agentic":
        from agentic_rag import run

        run(question, config=config)
    else:
        from tool_agent import run

        run(question, config=config)

    flush()
    print("\n✅ Trace envoyée : ouvre LangFuse → Tracing")
