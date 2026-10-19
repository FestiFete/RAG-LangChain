# ADR-0004 — Chroma persisté sur disque, indexation et question séparées

| Statut | Date | Phase |
|---|---|---|
| Remplacé par ADR-0023 (en production) | 2026-10-14 | V1 |

## Contexte

Il faut une base vectorielle locale qui matérialise les deux phases d'un RAG (indexation une fois, questions à volonté).

## Décision

**Chroma** persisté dans `chroma_db/` (distance cosinus) ; `ingest.py` indexe, `query.py` interroge ; réglages partagés dans `config.py`.

## Options écartées

| Option | Raison |
|---|---|
| InMemoryVectorStore | ré-indexation à chaque exécution |
| FAISS | sauvegarde manuelle |
| Qdrant/pgvector (Docker) | trop d'infrastructure pour débuter |

## Conséquences

- + Séparation nette des deux phases
- + Même modèle d'embedding garanti par `config.py`
- - Un seul processus, pas de passage à l'échelle

## Références

- APPRENTISSAGE.md §5
