# ADR-0034 — Abstraction du fournisseur de modèles (Ollama ou Bedrock)

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Continuer à développer et évaluer gratuitement en local tout en déployant sur Bedrock.

## Décision

Configuration par **variables d'environnement** (`MODEL_PROVIDER=ollama|bedrock`, identifiants de modèles, collection/index) : une fabrique renvoie le LLM et les embeddings adaptés ; aucun nom de modèle codé en dur.

## Options écartées

| Option | Raison |
|---|---|
| Deux bases de code | divergence garantie |
| Bedrock seulement | coût et réseau pour chaque essai local |

## Conséquences

- + Même code en local et en production ; comparaison des fournisseurs avec `experiment.py`
- - Deux index à maintenir (Chroma local, S3 Vectors en production)

## Références

- docs/roadmap-production.md P1
