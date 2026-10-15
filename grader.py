"""V3.1 — Le correcteur de pertinence : le LLM juge si un chunk aide à répondre à la question.

Concept clé : la SORTIE STRUCTURÉE. Au lieu de texte libre, on impose au LLM de répondre
selon un schéma (ici un booléen), directement exploitable par le code (un `if`).

Usage :
    uv run python grader.py "ma question"
    uv run python grader.py -v "ma question"   # affiche le texte complet de chaque chunk
"""

import sys

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

from config import LLM_MODEL
from query import vector_store


# Le schéma de la réponse attendue. La description du champ fait partie du prompt envoyé au LLM.
class Grade(BaseModel):
    relevant: bool = Field(description="true si au moins une phrase de l'extrait contient directement la réponse à la question")


grade_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu évalues si un extrait de la Constitution française permet de répondre à une question.\n"
     "Lis l'extrait EN ENTIER : il peut traiter de plusieurs sujets à la suite (par exemple une énumération).\n"
     "Réponds true si AU MOINS UNE phrase de l'extrait contient directement l'information demandée, "
     "même si le reste de l'extrait parle d'autre chose.\n"
     "Réponds false si aucune phrase ne répond : un extrait qui aborde seulement un thème voisin ne compte pas."),
    ("human", "Question : {question}\n\nExtrait :\n{document}"),
])

# with_structured_output : Ollama contraint la génération pour qu'elle respecte le schéma JSON de Grade.
# num_predict : garde-fou contre les générations sans fin (un booléen tient en quelques tokens).
grader_llm = ChatOllama(model=LLM_MODEL, temperature=0, reasoning=False, num_predict=50).with_structured_output(Grade)
grader = grade_prompt | grader_llm  # renvoie un objet Grade, pas du texte


def is_relevant(question: str, document: Document) -> bool:
    return grader.invoke({"question": question, "document": document.page_content}).relevant


if __name__ == "__main__":
    args = sys.argv[1:]
    verbose = "-v" in args
    questions = [a for a in args if a != "-v"] or [
        "Qui autorise la déclaration de guerre ?",
        "Que permet l'article 49 alinéa 3 ?",
        "Qui a gagné la Coupe du monde de football 2018 ?",
    ]
    for question in questions:
        print(f"\nQuestion : {question}")
        for doc in vector_store.similarity_search(question, k=4):
            verdict = "✅ pertinent" if is_relevant(question, doc) else "❌ écarté  "
            text = " ".join(doc.page_content.split())
            if verbose:  # le texte complet : exactement ce que le LLM a jugé
                print(f"\n  {verdict}  page {doc.metadata['page']:>2}\n  {text}")
            else:  # l'aperçu ne montre que le début : la phrase décisive peut être plus loin !
                print(f"  {verdict}  page {doc.metadata['page']:>2} | {text[:80]}...")
