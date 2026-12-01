"""Phase 2 du RAG — Question : question → retriever → prompt → LLM → réponse.

Usage :
    uv run python query.py                 # boucle de questions
    uv run python query.py -v              # mode verbeux : affiche les chunks récupérés
    uv run python query.py "ma question"   # une seule question
"""

import sys

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_ollama import ChatOllama, OllamaEmbeddings

from config import CHROMA_DIR, COLLECTION_NAME, EMBEDDING_MODEL, LLM_MODEL, K

# --- 1. Le retriever : rouvre la base Chroma et renvoie les k chunks les plus proches -----------
vector_store = Chroma(
    collection_name=COLLECTION_NAME,
    embedding_function=OllamaEmbeddings(model=EMBEDDING_MODEL),
    persist_directory=CHROMA_DIR,
)


def format_docs(docs: list[Document]) -> str:
    """Transforme la liste de chunks en un seul texte, chaque chunk précédé de sa page."""
    return "\n\n".join(f"[page {doc.metadata['page']}]\n{doc.page_content}" for doc in docs)


# --- 2. Le prompt : la consigne + le contexte récupéré + la question ---------------------------
prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es un assistant qui répond à des questions sur la Constitution française de 1958.\n"
     "Réponds UNIQUEMENT à partir du contexte ci-dessous, jamais avec tes propres connaissances.\n"
     "Si le contexte ne contient pas la réponse, réponds exactement : "
     "« Je ne sais pas : cette information n'est pas dans la Constitution. »\n"
     "Réponds en français, de façon concise, et cite la ou les pages utilisées, par exemple (page 3).\n\n"
     "Contexte :\n{context}"),
    ("human", "{question}"),
])

# --- 3. Le LLM -----------------------------------------------------------------------------------
# temperature=0 : réponses les plus déterministes possibles (pas de créativité, on veut des faits).
# reasoning=False : désactive le mode "réflexion" de Qwen3 (~6 s de plus par réponse sinon).
llm = ChatOllama(model=LLM_MODEL, temperature=0, reasoning=False)

# --- 4. La chaîne LCEL : chaque "|" passe la sortie d'une étape en entrée de la suivante ---------
#   question ──┬─► retriever ─► format_docs ─► {context} ─┐
#              └─────────── RunnablePassthrough ─► {question} ┴─► prompt ─► llm ─► texte
def build_rag_chain(k: int = K, store: Chroma | None = None):
    """Construit la chaîne RAG ; k et la base (store) sont paramétrables pour pouvoir les comparer."""
    retriever = (store or vector_store).as_retriever(search_kwargs={"k": k})
    return (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()  # extrait le texte du message renvoyé par le LLM
    )


rag_chain = build_rag_chain()


def show_retrieved(question: str) -> None:
    """Mode verbeux : refait la recherche AVEC les scores, uniquement pour l'affichage."""
    print("\n--- Chunks récupérés ---")
    for doc, distance in vector_store.similarity_search_with_score(question, k=K):
        preview = " ".join(doc.page_content.split())[:110]
        print(f"  page {doc.metadata['page']:>2}  similarité {1 - distance:.3f}  | {preview}...")
    print("------------------------")


def ask(question: str, verbose: bool) -> None:
    if verbose:
        show_retrieved(question)
    print("\nRéponse : ", end="", flush=True)
    for token in rag_chain.stream(question):  # stream : affiche la réponse au fur et à mesure
        print(token, end="", flush=True)
    print("\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    verbose = "-v" in args
    questions = [a for a in args if a != "-v"]

    if questions:
        for q in questions:
            print(f"\nQuestion : {q}")
            ask(q, verbose)
    else:
        print("Pose tes questions sur la Constitution (Entrée vide pour quitter).")
        while question := input("\nQuestion : ").strip():
            ask(question, verbose)
