"""V4.2 — Charger le jeu de référence (eval_questions.json) dans LangFuse sous forme de DATASET.

Relançable sans risque : chaque élément a un identifiant fixe (son "id"), donc il est mis à jour, pas dupliqué.

Usage :
    uv run python upload_dataset.py
"""

import json

from observability import get_client

DATASET_NAME = "constitution-reference"

if __name__ == "__main__":
    langfuse = get_client()
    with open("eval_questions.json", encoding="utf-8") as f:
        questions = json.load(f)

    langfuse.create_dataset(
        name=DATASET_NAME,
        description="Questions de référence sur la Constitution de 1958 (pages et mots-clés attendus vérifiés)",
    )
    for q in questions:
        langfuse.create_dataset_item(
            dataset_name=DATASET_NAME,
            id=f"{DATASET_NAME}-{q['id']}",  # identifiant fixe → mise à jour au lieu d'un doublon
            input={"question": q["question"]},
            expected_output={"pages": q["expected_pages"], "keywords": q["expected_keywords"]},
            metadata={"type": q["type"], "note": q["note"]},
        )
    langfuse.flush()

    dataset = langfuse.get_dataset(DATASET_NAME)
    print(f"✅ Dataset '{DATASET_NAME}' : {len(dataset.items)} éléments")
