# ADR-0019 — Rejet de la recherche hybride BM25 + embeddings

| Statut | Date | Phase |
|---|---|---|
| Rejeté | 2026-10-15 | Piste 1 |

## Contexte

La recherche hybride est souvent recommandée pour retrouver des identifiants exacts (« 49 »).

## Décision

**Ne pas adopter** la recherche hybride ; conserver `hybrid_search.py` comme référence.

## Options écartées

| Option | Raison |
|---|---|
| Hybride brut (RRF 1:1) | Hit@1 10/11 → 7/11 |
| Titre renforcé + fusion pondérée | toujours 7/11 |

## Conséquences

- + Résultat négatif documenté : les questions paraphrasent le texte (terrain des embeddings)
- - Le besoin d'identifiants exacts est couvert autrement (ADR-0020)

## Références

- APPRENTISSAGE.md §18
