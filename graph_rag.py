"""V2 — Le même RAG, réécrit sous forme de graphe LangGraph.

    START ─► [retrieve] ─► [generate] ─► [add_sources] ─► END

Usage :
    uv run python graph_rag.py "ma question"
"""

import sys
from typing import TypedDict

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import END, START, StateGraph

from config import K
from query import format_docs, llm, prompt, vector_store


# --- 1. L'ÉTAT : le dictionnaire partagé qui circule de nœud en nœud ----------------------------
class RAGState(TypedDict):
    question: str
    documents: list[Document]
    answer: str


# --- 2. LES NŒUDS : des fonctions qui lisent l'état et renvoient UNIQUEMENT ce qu'elles modifient -
# def retrieve(state: RAGState) -> dict:
#     documents = vector_store.similarity_search(state["question"], k=K)
#     return {"documents": documents}  # LangGraph fusionne ce dict dans l'état

def retrieve(state: RAGState) -> dict:
    documents = vector_store.similarity_search(state["question"], k=K)
    return {"documents": documents, "question": state["question"].upper()}


def generate(state: RAGState) -> dict:
    chain = prompt | llm | StrOutputParser()  # la partie "génération" de la chaîne LCEL de la V1
    answer = chain.invoke({"context": format_docs(state["documents"]), "question": state["question"]})
    return {"answer": answer}


def add_sources(state: RAGState) -> dict:
    # Un set {...} élimine les doublons (plusieurs chunks d'une même page), sorted() les ordonne.
    pages = sorted({doc.metadata["page"] for doc in state["documents"]})
    sources = ", ".join(f"page {page}" for page in pages)
    # On LIT la réponse produite par `generate`, et on renvoie la clé "answer" complétée :
    # LangGraph REMPLACE l'ancienne valeur de "answer" par celle-ci.
    return {"answer": f"{state['answer']}\n\nSources : {sources}"}


# --- 3. LE GRAPHE : on déclare les nœuds, puis les arêtes (l'ordre d'exécution) ------------------
builder = StateGraph(RAGState)
builder.add_node("retrieve", retrieve)
builder.add_node("generate", generate)
builder.add_node("add_sources", add_sources)  # déclarer un nœud ne suffit pas…
builder.add_edge(START, "retrieve")
builder.add_edge("retrieve", "generate")
builder.add_edge("generate", "add_sources")  # …il faut aussi le relier : generate → add_sources
builder.add_edge("add_sources", END)  #                                   add_sources → END

graph = builder.compile()  # vérifie la structure et produit un Runnable (invoke, stream...)


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Qui autorise la déclaration de guerre ?"

    print("=== Le graphe (format Mermaid) ===")
    print(graph.get_graph().draw_mermaid())

    # stream_mode="updates" : après chaque nœud, on reçoit {nom_du_nœud: ce_qu'il_a_modifié}
    print(f"=== Exécution pas à pas ===\nQuestion : {question}\n")
    for step in graph.stream({"question": question}, stream_mode="updates"):
        for node, update in step.items():
            print(f"▶ nœud '{node}' a mis à jour : {list(update)}")
            if "documents" in update:
                for doc in update["documents"]:
                    print(f"    page {doc.metadata['page']} | {' '.join(doc.page_content.split())[:90]}...")
            if "answer" in update:
                print(f"    {update['answer']}")

    final = graph.invoke({"question": question})
    print(f"\nQuestion dans l'état final : {final['question']!r}")

