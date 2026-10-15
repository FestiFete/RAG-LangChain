"""V3 bis — Agent à outils (ReAct) : c'est le LLM qui décide de tout.

    START → force_search → tools → agent ─┬─ le LLM demande un outil → tools → agent (boucle)
                                          └─ le LLM répond            → END

    force_search impose un premier appel d'outil (Ollama ignore tool_choice="any") : get_article si la
    question cite un article, search_constitution sinon. Ensuite, le LLM décide librement.

Contraste avec agentic_rag.py : là-bas, NOUS avions dessiné chaque décision (routeur, correcteur...).
Ici, le graphe est minimal : le LLM choisit s'il cherche, quel outil, avec quelle requête, et quand s'arrêter.

Usage :
    uv run python tool_agent.py "ma question"
"""

import re
import sys

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agentic_rag import ARTICLE_REFERENCE, articles_store, lookup_article
from config import K_AGENTIC, LLM_MODEL
from query import format_docs

MAX_STEPS = 10  # garde-fou : nombre maximal d'étapes du graphe (≈ 4 allers-retours agent ↔ outils)


# --- LES OUTILS : des fonctions Python que le LLM peut appeler ----------------------------------------
# Le LLM ne voit QUE le nom, la docstring et les paramètres : ils doivent être clairs, c'est son "mode d'emploi".
# response_format="content_and_artifact" : le LLM reçoit le texte (content), le code garde les Documents (artifact).
@tool(response_format="content_and_artifact")
def search_constitution(query: str) -> tuple[str, list[Document]]:
    """Recherche dans la Constitution française de 1958 les passages dont le SENS est proche de la requête.
    À utiliser pour une question sur un thème (ex. « qui vote les lois », « durée du mandat présidentiel »)."""
    docs = articles_store.similarity_search(query, k=K_AGENTIC)
    return format_docs(docs), docs


@tool(response_format="content_and_artifact")
def get_article(number: str) -> tuple[str, list[Document]]:
    """Renvoie le texte exact d'un article de la Constitution à partir de son numéro.
    À utiliser quand la question cite un article précis. Exemples de numéro : '49', '34-1', '1'."""
    docs = lookup_article({"article": number})["documents"]
    if not docs and (base := re.match(r"\s*(\d+)\s*[.\-]\s*\d+\s*$", number)):
        # Outil TOLÉRANT : « 49-3 » ou « 49.3 » n'existe pas → on essaie l'article « 49 ».
        # (« 34-1 », qui existe vraiment, a déjà été trouvé à la ligne précédente.)
        docs = lookup_article({"article": base.group(1)})["documents"]
    if not docs:
        # Un message d'erreur UTILE : c'est le LLM qui le lit, il doit lui permettre de se corriger.
        return (
            f"Aucun article numéro '{number}'. Si la question vise un alinéa (ex. « 49 alinéa 3 » ou « 49.3 »), "
            "rappelle get_article avec le seul numéro de l'article (ex. '49'). "
            "Sinon, utilise search_constitution."
        ), []
    return format_docs(docs), docs


tools = [search_constitution, get_article]

SYSTEM_PROMPT = (
    "Tu es un assistant qui répond à des questions sur la Constitution française de 1958.\n"
    "Pour toute question sur la Constitution, utilise d'abord tes outils pour trouver le texte.\n"
    "Si un outil renvoie une erreur ou rien d'utile, lis son message et essaie une autre approche "
    "(autre paramètre ou autre outil) avant de conclure.\n"
    "Réponds UNIQUEMENT à partir des résultats des outils, jamais avec tes propres connaissances.\n"
    "Si les outils ne donnent pas la réponse, réponds exactement : "
    "« Je ne sais pas : cette information n'est pas dans la Constitution. »\n"
    "Réponds en français, de façon concise, et cite la ou les pages utilisées, par exemple (page 3)."
)

# bind_tools : envoie au LLM la description (JSON Schema) des outils à chaque appel.
agent_llm = ChatOllama(model=LLM_MODEL, temperature=0, reasoning=False, num_predict=500).bind_tools(tools)


# --- LE GRAPHE : un seul nœud "intelligent", un nœud qui exécute les outils, et une boucle ------------
def agent(state: MessagesState) -> dict:
    response = agent_llm.invoke([SystemMessage(SYSTEM_PROMPT)] + state["messages"])
    return {"messages": [response]}  # AJOUTÉ à l'historique (reducer add_messages), pas remplacé


def force_search(state: MessagesState) -> dict:
    """Premier tour imposé par le graphe : le bon outil selon la question (routeur de la V3)."""
    question = state["messages"][-1].content
    match = ARTICLE_REFERENCE.search(question)
    if match:  # la question cite un article → texte exact de l'article
        forced_call = {"name": "get_article", "args": {"number": match.group(1) or match.group(2)}, "id": "recherche-imposee"}
    else:  # sinon → recherche sémantique avec la question telle quelle
        forced_call = {"name": "search_constitution", "args": {"query": question}, "id": "recherche-imposee"}
    return {"messages": [AIMessage(content="", tool_calls=[forced_call])]}


builder = StateGraph(MessagesState)  # état prédéfini : {"messages": [...]} avec le reducer add_messages
builder.add_node("agent", agent)
builder.add_node("tools", ToolNode(tools))  # exécute les appels d'outils demandés par le LLM
builder.add_node("force_search", force_search)
builder.add_edge(START, "force_search")  # 1er tour imposé : on cherche toujours au moins une fois
builder.add_edge("force_search", "tools")
builder.add_conditional_edges("agent", tools_condition)  # tool_calls ? → "tools", sinon → END
builder.add_edge("tools", "agent")  # la boucle : le LLM relit les résultats et décide de la suite

graph = builder.compile()


def run(question: str, verbose: bool = True, config: dict | None = None) -> dict:
    """Exécute l'agent et renvoie {"answer", "documents", "tool_calls"}.

    config : configuration LangChain optionnelle (ex. le traçage LangFuse de observability.py).
    """
    if verbose:
        print(f"\nQuestion : {question}")
    result = graph.invoke({"messages": [("human", question)]}, {**(config or {}), "recursion_limit": MAX_STEPS})
    documents, tool_calls = [], []
    for message in result["messages"]:
        if isinstance(message, AIMessage) and message.tool_calls:
            for call in message.tool_calls:
                tool_calls.append(f"{call['name']}({call['args']})")
                if verbose:
                    print(f"  🧠 agent  → appelle {call['name']}({call['args']})")
        elif isinstance(message, ToolMessage):
            documents.extend(message.artifact or [])
            if verbose:
                print(f"  🔧 outil  → pages {[d.metadata['page'] for d in message.artifact or []]}")
    answer = result["messages"][-1].content
    if verbose:
        print(f"  💬 réponse → {' '.join(answer.split())}")
    return {"answer": answer, "documents": documents, "tool_calls": tool_calls}


if __name__ == "__main__":
    print(graph.get_graph().draw_mermaid())
    for q in sys.argv[1:] or [
        "Qui autorise la déclaration de guerre ?",
        "Que permet l'article 49 alinéa 3 ?",
        "Qui a gagné la Coupe du monde de football 2018 ?",
        "Le Président peut-il dissoudre l'Assemblée nationale, et combien de temps dure son mandat ?",
    ]:
        run(q)
