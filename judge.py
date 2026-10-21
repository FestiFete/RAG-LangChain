"""V4.3 — Un LLM juge de FIDÉLITÉ : chaque affirmation de la réponse est-elle appuyée par le contexte ?

Choix de conception : le juge ne voit PAS la question, seulement le contexte et la réponse.
Le biais qui a trompé le générateur (le cadrage d'une question à fausse prémisse) est ainsi retiré du dispositif.

Usage :
    uv run python judge.py              # méta-évaluation : le juge retrouve-t-il les verdicts connus ?
    uv run python judge.py --no-think   # idem, sans le mode réflexion
"""

import json
import sys
import time

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

from config import K_AGENTIC, LLM_MODEL
from query import format_docs, vector_store


class Faithfulness(BaseModel):
    faithful: bool = Field(
        description="true si TOUTES les affirmations de la réponse sont appuyées par le contexte ; "
        "false si au moins une affirmation est absente du contexte ou le contredit"
    )


judge_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu vérifies la FIDÉLITÉ d'une réponse par rapport à un contexte extrait de la Constitution française.\n"
     "Examine chaque affirmation factuelle de la réponse (faits, chiffres, noms d'institutions, numéros d'articles) "
     "et vérifie qu'elle est explicitement appuyée par le contexte.\n"
     "- Une seule affirmation absente du contexte ou contredite par lui suffit : la réponse n'est pas fidèle.\n"
     "- Une réponse INCOMPLÈTE peut être fidèle : on ne juge pas ce qui manque, seulement ce qui est affirmé.\n"
     "- Les numéros de page cités ne comptent pas.\n"
     "- Les alinéas ne sont pas numérotés dans le texte : le 3e paragraphe d'un article est son « alinéa 3 ». "
     "Une telle référence, déduite de l'ordre du texte, est acceptable.\n"
     "- Une reformulation qui garde le sens (synonyme, terme courant pour un terme juridique) est acceptable. "
     "En revanche, un nom d'institution, un chiffre, une durée ou un mode de scrutin différents du texte ne le sont pas."),
    ("human", "Contexte :\n{context}\n\nRéponse à vérifier :\n{answer}"),
])


def build_judge(think: bool = True):
    # Évaluation hors ligne : on peut se permettre le mode réflexion (lent mais plus attentif).
    # num_predict large : avec la réflexion, les tokens de "pensée" comptent aussi.
    llm = ChatOllama(model=LLM_MODEL, temperature=0, reasoning=think, num_predict=3000 if think else 50)
    return judge_prompt | llm.with_structured_output(Faithfulness)


REFUSAL = "Je ne sais pas : cette information n'est pas dans la Constitution."


def is_refusal(answer: str) -> bool:
    """Un refus n'affirme rien : il est fidèle par définition. Du code, pas besoin du LLM (cf. V3.3).

    Comparaison EXACTE (aux espaces près) : une réponse qui commence par le refus puis ajoute des
    affirmations (« …avant 2000, le mandat était de sept ans ») doit passer par le juge (ADR-0038).
    """
    return " ".join(answer.split()) == REFUSAL


def is_faithful(judge, documents: list[Document], answer: str) -> bool:
    if is_refusal(answer):
        return True
    return judge.invoke({"context": format_docs(documents), "answer": answer}).faithful


def context_for(spec: dict) -> list[Document]:
    """Reconstitue le contexte d'un cas étiqueté avec les mêmes outils que le RAG."""
    if "article" in spec:
        from agentic_rag import lookup_article

        return lookup_article({"article": spec["article"]})["documents"]
    return vector_store.similarity_search(spec["search"], k=K_AGENTIC)


if __name__ == "__main__":
    think = "--no-think" not in sys.argv
    judge = build_judge(think)
    with open("judge_cases.json", encoding="utf-8") as f:
        cases = json.load(f)

    print(f"Méta-évaluation du juge ({LLM_MODEL}, réflexion {'activée' if think else 'désactivée'})\n")
    correct, start = 0, time.time()
    for case in cases:
        t = time.time()
        try:
            verdict = is_faithful(judge, context_for(case["context"]), case["answer"])
        except Exception:  # sortie illisible du juge avec réflexion (intermittent) : repli sans réflexion
            verdict = is_faithful(build_judge(think=False), context_for(case["context"]), case["answer"])
            print("     (repli sans réflexion)")
        ok = verdict == case["faithful"]
        correct += ok
        print(f"  {'✅' if ok else '❌'} {case['id']:<26} attendu {'fidèle' if case['faithful'] else 'INFIDÈLE':<9}"
              f" → juge : {'fidèle' if verdict else 'INFIDÈLE':<9} ({time.time() - t:.0f} s)")
    print(f"\nAccord avec les verdicts connus : {correct}/{len(cases)}  ({time.time() - start:.0f} s)")
