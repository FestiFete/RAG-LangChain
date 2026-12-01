"""V3 — RAG agentique : routeur + graphe correctif (arêtes conditionnelles + boucle).

    START → route_question ─┬─ "article"      → lookup_article ─┬─ trouvé     → generate → END
                            │                                   └─ introuvable → retrieve
                            ├─ "hors_sujet"   → give_up → END
                            └─ "constitution" → retrieve → grade_documents ─┬─ pertinents    → generate → END
                                                    ▲                       ├─ aucun, essais → rewrite ─┐
                                                    └───────────────────────┼───────────────────────────┘
                                                                            └─ aucun, fin    → give_up  → END

Usage :
    uv run python agentic_rag.py "ma question"
"""

import re
import sys
from typing import Literal, TypedDict

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from config import AGENTIC_COLLECTION, CHROMA_DIR, K_AGENTIC, LLM_MODEL, MAX_REWRITES
from grader import is_relevant
from query import format_docs, llm, prompt, vector_store

# Piste 1.3 : la V3 utilise le découpage par article (un chunk = un article, alinéas numérotés)
articles_store = Chroma(
    collection_name=AGENTIC_COLLECTION, embedding_function=vector_store.embeddings, persist_directory=CHROMA_DIR
)

REFUSAL = "Je ne sais pas : cette information n'est pas dans la Constitution."


# --- L'ÉTAT ----------------------------------------------------------------------------------------
class AgenticState(TypedDict):
    question: str  # la question de l'utilisateur : JAMAIS modifiée (cf. exercice 2 de la V2)
    route: str  # la stratégie choisie par le routeur
    article: str | None  # le numéro d'article cité dans la question, s'il y en a un
    search_query: str  # la requête envoyée au retriever (reformulée si besoin)
    documents: list[Document]  # les chunks récupérés, puis filtrés par le correcteur
    rewrites: int  # nombre de reformulations déjà faites (pour le garde-fou)
    answer: str


# --- LE ROUTEUR : du CODE pour ce qui est déterministe, le LLM pour ce qui demande de comprendre ------
# 1) Une référence d'article (« article 49 », « article premier », « 49.3 ») est un MOTIF : une regex suffit.
#    (Testé : le LLM inventait des numéros d'article pour des questions qui n'en citent aucun.)
#    Forme courte limitée à « le 49.3 » / « le 49-3 », pour ne pas confondre avec « 5.5 ans ».
ARTICLE_REFERENCE = re.compile(r"\barticle\s+(premier|1er|\d+(?:\s*-\s*\d+)?)|\ble\s+(\d{1,2})[.\-]\d\b", re.IGNORECASE)


# 2) « La question a-t-elle un rapport avec le sujet ? » demande de COMPRENDRE la langue : le LLM, avec un
#    choix fermé (un booléen), sans champ texte libre qu'il pourrait remplir de n'importe quoi.
class OnTopic(BaseModel):
    on_topic: bool = Field(
        description="true si la question porte sur la Constitution, les institutions, le droit ou la vie politique "
        "en France ; false sinon (sport, cuisine, météo, culture générale...)"
    )


topic_prompt = ChatPromptTemplate.from_messages([
    ("system", "Tu aiguilles des questions destinées à un assistant spécialisé dans la Constitution française de 1958."),
    ("human", "{question}"),
])
# num_predict : garde-fou contre les générations sans fin (un booléen tient en quelques tokens).
topic_classifier = topic_prompt | ChatOllama(
    model=LLM_MODEL, temperature=0, reasoning=False, num_predict=50
).with_structured_output(OnTopic)


def route_question(state: AgenticState) -> dict:
    match = ARTICLE_REFERENCE.search(state["question"])
    if match:  # pas besoin du LLM : la question cite un article
        return {"route": "article", "article": match.group(1) or match.group(2)}
    on_topic = topic_classifier.invoke({"question": state["question"]}).on_topic
    return {"route": "constitution" if on_topic else "hors_sujet", "article": None}


# --- LA RECHERCHE EXACTE D'ARTICLE : un FILTRE DE MÉTADONNÉE (piste 1.3) ---------------------------
# Grâce au découpage structurel, chaque chunk porte sa métadonnée « article » : plus besoin de regex
# sur les titres ni de parcours dans l'ordre de lecture (l'ancienne version faisait ~30 lignes).
def lookup_article(state: AgenticState) -> dict:
    number = (state.get("article") or "").strip().lower().replace(" ", "")
    number = "1" if number in {"premier", "1er"} else number
    found = articles_store.get(
        where={"$and": [{"article": number}, {"texte": "Constitution de 1958"}]},  # pas la Charte !
        include=["documents", "metadatas"],
    )
    docs = [Document(page_content=t, metadata=m) for t, m in zip(found["documents"], found["metadatas"], strict=True)]
    # un article long est découpé en plusieurs chunks : on les remet dans l'ordre des alinéas
    return {"documents": sorted(docs, key=lambda d: int(d.metadata["alineas"].split("-")[0]))}


# --- LE CHEMIN SÉMANTIQUE (V3.2) ---------------------------------------------------------------------
def retrieve(state: AgenticState) -> dict:
    query = state.get("search_query") or state["question"]  # 1er passage : la question d'origine
    return {"documents": articles_store.similarity_search(query, k=K_AGENTIC)}


def grade_documents(state: AgenticState) -> dict:
    # On juge chaque chunk par rapport à la question D'ORIGINE (c'est à elle qu'il faut répondre).
    relevant = [doc for doc in state["documents"] if is_relevant(state["question"], doc)]
    return {"documents": relevant}


rewrite_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu reformules une question pour améliorer une recherche dans le texte de la Constitution française.\n"
     "La recherche précédente n'a trouvé aucun passage pertinent.\n"
     "Utilise des synonymes et les termes juridiques que le texte constitutionnel emploie probablement.\n"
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
    # Pas besoin d'appeler le LLM : refus déterministe.
    return {"answer": REFUSAL}


# --- LES DÉCISIONS : des fonctions qui lisent l'état et renvoient le NOM du prochain nœud -------------
def decide_route(state: AgenticState) -> Literal["lookup_article", "retrieve", "give_up"]:
    if state["route"] == "article" and state.get("article"):
        return "lookup_article"
    if state["route"] == "hors_sujet":
        return "give_up"
    return "retrieve"


def decide_after_lookup(state: AgenticState) -> Literal["generate", "retrieve"]:
    return "generate" if state["documents"] else "retrieve"  # article introuvable → recherche sémantique


def decide_after_grading(state: AgenticState) -> Literal["generate", "rewrite", "give_up"]:
    if state["documents"]:
        return "generate"
    if state.get("rewrites", 0) < MAX_REWRITES:
        return "rewrite"
    return "give_up"


# --- LE GRAPHE ---------------------------------------------------------------------------------------
builder = StateGraph(AgenticState)
for name, node in [
    ("route_question", route_question),
    ("lookup_article", lookup_article),
    ("retrieve", retrieve),
    ("grade_documents", grade_documents),
    ("rewrite", rewrite),
    ("generate", generate),
    ("give_up", give_up),
]:
    builder.add_node(name, node)

builder.add_edge(START, "route_question")
builder.add_conditional_edges("route_question", decide_route)  # ← aiguillage n°1 : la stratégie
builder.add_conditional_edges("lookup_article", decide_after_lookup)  # ← aiguillage n°2 : article trouvé ?
builder.add_edge("retrieve", "grade_documents")
builder.add_conditional_edges("grade_documents", decide_after_grading)  # ← aiguillage n°3 : pertinent ?
builder.add_edge("rewrite", "retrieve")  # ← la boucle
builder.add_edge("generate", END)
builder.add_edge("give_up", END)

graph = builder.compile()


def run(question: str, verbose: bool = True, config: dict | None = None) -> dict:
    """Exécute le graphe (en affichant chaque étape si verbose) et renvoie l'état final.

    config : configuration LangChain optionnelle (ex. le traçage LangFuse de observability.py).
    """
    if verbose:
        print(f"\nQuestion : {question}")
    final = {"question": question}
    for step in graph.stream({"question": question, "rewrites": 0}, config, stream_mode="updates"):
        for node, update in step.items():
            final.update(update)
            if not verbose:
                continue
            if node == "route_question":
                print(f"  ▶ route_question  → {update['route']}" + (f" (article {update['article']})" if update["article"] else ""))
            elif node in ("retrieve", "lookup_article"):
                print(f"  ▶ {node:<15} → pages {[d.metadata['page'] for d in update['documents']]}")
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
        "Que dit l'article 89 ?",
        "Qui a gagné la Coupe du monde de football 2018 ?",
        "Quel est le salaire du Président de la République ?",
    ]:
        run(q)
