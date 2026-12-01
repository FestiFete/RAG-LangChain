"""Étape 3 — Transformer du texte en vecteurs (embeddings) et mesurer leur similarité."""

import math

from langchain_ollama import OllamaEmbeddings

# Le modèle d'embedding tourne dans Ollama (en local). Il transforme un texte en une liste de nombres.
embeddings = OllamaEmbeddings(model="bge-m3")


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Similarité cosinus : 1 = même direction (même sens), 0 = aucun rapport."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b)


if __name__ == "__main__":
    # 1. À quoi ressemble un embedding ?
    vector = embeddings.embed_query("Le Président de la République est élu pour cinq ans.")
    print(f"Dimension du vecteur : {len(vector)}")
    print(f"Les 8 premières valeurs : {[round(v, 4) for v in vector[:8]]}\n")

    # 2. La similarité capture le SENS, pas les mots.
    question = "Qui autorise la guerre ?"
    passages = [
        "La déclaration de guerre est autorisée par le Parlement.",                      # art. 35 (proche, peu de mots communs)
        "Le Président de la République est le chef des armées.",                           # art. 15 (sujet voisin)
        "Le Président de la République est élu pour cinq ans au suffrage universel direct.",  # art. 6 (autre sujet)
        "Pour réussir une pâte à crêpes, laissez-la reposer une heure.",                   # hors sujet
    ]

    # embed_query  : pour une question (certains modèles la traitent différemment d'un document)
    # embed_documents : pour une liste de passages à indexer
    q_vec = embeddings.embed_query(question)
    p_vecs = embeddings.embed_documents(passages)

    print(f"Question : {question!r}\n")
    scored = sorted(
        ((cosine_similarity(q_vec, p_vec), passage) for passage, p_vec in zip(passages, p_vecs, strict=True)),
        reverse=True,
    )
    for score, passage in scored:
        print(f"  {score:.3f}  {passage}")

    # 3. Le vrai test : AUCUN mot en commun entre la question et la bonne réponse.
    question = "Combien de temps dure le mandat du chef de l'État ?"
    passages = [
        "Le Président de la République est élu pour cinq ans au suffrage universel direct.",  # art. 6 (la réponse)
        "La durée des pouvoirs de chaque assemblée est fixée par la loi organique.",         # art. 25 (mots "durée", proche)
        "Le Premier ministre dirige l'action du Gouvernement.",                              # art. 21 (autre sujet)
    ]
    q_vec = embeddings.embed_query(question)
    p_vecs = embeddings.embed_documents(passages)

    print(f"\nQuestion : {question!r}\n")
    scored = sorted(
        ((cosine_similarity(q_vec, p_vec), passage) for passage, p_vec in zip(passages, p_vecs, strict=True)),
        reverse=True,
    )
    for score, passage in scored:
        print(f"  {score:.3f}  {passage}")
