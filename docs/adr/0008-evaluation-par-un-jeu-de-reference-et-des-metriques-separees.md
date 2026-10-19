# ADR-0008 — Évaluation par un jeu de référence et des métriques séparées

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V1 |

## Contexte

Sans mesure, chaque modification se juge à l'impression sur deux ou trois questions.

## Décision

`eval_questions.json` (13 questions dont 3 pièges, pages attendues **calculées sur le texte**) et `evaluate.py` : Hit@k et MRR (recherche), mots-clés et citations (génération).

## Options écartées

| Option | Raison |
|---|---|
| Jugement à l'œil | subjectif, non reproductible |
| RAGAS / LLM juge d'emblée | trop de concepts d'un coup ; ajouté en V4 |

## Conséquences

- + Distingue échec de recherche et échec de génération
- + Devient un dataset LangFuse en V4
- - 13 questions : une question vaut ~8 % ; risque de surapprentissage du jeu de test

## Références

- APPRENTISSAGE.md §7
