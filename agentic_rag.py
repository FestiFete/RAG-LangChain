"""V3.2 — RAG correctif : le graphe prend des décisions (arêtes conditionnelles + boucle).

    START → retrieve → grade_documents ─┬─ des chunks pertinents       → generate → END
                ▲                       ├─ aucun, et essais restants   → rewrite ─┐
                └───────────────────────┼──────────────────────────────────────────┘
                                        └─ aucun, plus d'essais        → give_up  → END

Usage :
    uv run python agentic_rag.py "ma question"
"""

import sys
from typing import Literal, TypedDict

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph

from config import K_AGENTIC, MAX_REWRITES
from grader import is_relevant
from query import format_docs, llm, prompt, vector_store

REFUSAL = "Je ne sais pas : cette information n'est pas dans la Constitution."


# --- L'ÉTAT ----------------------------------------------------------------------------------------
class AgenticState(TypedDict):
    question: str  # la question de l'utilisateur : JAMAIS modifiée (cf. exercice 2 de la V2)
    search_query: str  # la requête envoyée au retriever (reformulée si besoin)
    documents: list[Document]  # les chunks récupérés, puis filtrés par le correcteur
    rewrites: int  # nombre de reformulations déjà faites (pour le garde-fou)
    answer: str


# --- LES NŒUDS -------------------------------------------------------------------------------------
def retrieve(state: AgenticState) -> dict:
    query = state.get("search_query") or state["question"]  # 1er passage : la question d'origine
    return {"documents": vector_store.similarity_search(query, k=K_AGENTIC)}


def grade_documents(state: AgenticState) -> dict:
    # On juge chaque chunk par rapport à la question D'ORIGINE (c'est à elle qu'il faut répondre).
    relevant = [doc for doc in state["documents"] if is_relevant(state["question"], doc)]
    return {"documents": relevant}


rewrite_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu reformules une question pour améliorer une recherche dans le texte de la Constitution française.\n"
     "La recherche précédente n'a trouvé aucun passage pertinent.\n"
     "Remplace les références (numéros d'articles, sigles, expressions courantes) par une description "
     "de leur contenu, avec les termes que le texte constitutionnel utilise probablement.\n"
     "Réponds uniquement par la question reformulée, sans commentaire."),
    ("human", "Question d'origine : {question}\nDernière recherche (infructueuse) : {search_query}"),
])
rewriter = rewrite_prompt | llm | StrOutputParser()


def rewrite(state: AgenticState) -> dict:
    new_query = rewriter.invoke({
        "question": state["question"],
        "search_query": state.get("search_query") or state["question"],
    })
    return {"search_query": new_query.strip(), "rewrites": state.get("rewrites", 0) + 1}


def generate(state: AgenticState) -> dict:
    chain = prompt | llm | StrOutputParser()
    answer = chain.invoke({"context": format_docs(state["documents"]), "question": state["question"]})
    return {"answer": answer}


def give_up(state: AgenticState) -> dict:
    # Pas besoin d'appeler le LLM : aucun chunk pertinent → refus déterministe.
    return {"answer": REFUSAL}


# --- LA DÉCISION : une fonction qui lit l'état et renvoie le NOM du prochain nœud --------------------
def decide_after_grading(state: AgenticState) -> Literal["generate", "rewrite", "give_up"]:
    if state["documents"]:
        return "generate"
    if state.get("rewrites", 0) < MAX_REWRITES:
        return "rewrite"
    return "give_up"


# --- LE GRAPHE ---------------------------------------------------------------------------------------
builder = StateGraph(AgenticState)
builder.add_node("retrieve", retrieve)
builder.add_node("grade_documents", grade_documents)
builder.add_node("rewrite", rewrite)
builder.add_node("generate", generate)
builder.add_node("give_up", give_up)

builder.add_edge(START, "retrieve")
builder.add_edge("retrieve", "grade_documents")
builder.add_conditional_edges("grade_documents", decide_after_grading)  # ← l'aiguillage
builder.add_edge("rewrite", "retrieve")  # ← la boucle
builder.add_edge("generate", END)
builder.add_edge("give_up", END)

graph = builder.compile()


def run(question: str) -> dict:
    """Exécute le graphe en affichant chaque étape, et renvoie l'état final."""
    print(f"\nQuestion : {question}")
    final = {}
    for step in graph.stream({"question": question, "rewrites": 0}, stream_mode="updates"):
        for node, update in step.items():
            final.update(update)
            if node == "retrieve":
                print(f"  ▶ retrieve        → pages {[d.metadata['page'] for d in update['documents']]}")
            elif node == "grade_documents":
                print(f"  ▶ grade_documents → gardées {[d.metadata['page'] for d in update['documents']]}")
            elif node == "rewrite":
                print(f"  ▶ rewrite #{update['rewrites']}      → « {update['search_query']} »")
            else:
                print(f"  ▶ {node:<15} → {' '.join(update['answer'].split())}")
    return final


if __name__ == "__main__":
    print(graph.get_graph().draw_mermaid())
    for q in sys.argv[1:] or [
        "Qui autorise la déclaration de guerre ?",
        "Que permet l'article 49 alinéa 3 ?",
        "Qui a gagné la Coupe du monde de football 2018 ?",
    ]:
        run(q)
