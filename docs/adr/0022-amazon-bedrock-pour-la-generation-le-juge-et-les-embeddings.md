# ADR-0022 — Amazon Bedrock pour la génération, le juge et les embeddings

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Ollama exigerait en production une instance GPU (~400-700 €/mois) ou serait trop lent sur CPU.

## Décision

**Amazon Bedrock** : Claude (génération et juge, via profil d'inférence UE) et un modèle d'embedding multilingue (Titan Text Embeddings V2 ou Cohere Embed Multilingual v3, à départager par la mesure). Accès par rôles IAM. Ollama reste disponible en développement local (ADR-0034).

## Options écartées

| Option | Raison |
|---|---|
| EC2 GPU + Ollama | coût fixe élevé |
| EC2 CPU + Ollama | 20-60 s par réponse |

## Conséquences

- + Paiement à l'usage, aucun secret, données dans AWS
- + Répond à la piste 2 (modèle plus capable), mesurable avec `experiment.py`
- - Ré-indexation obligatoire (vecteurs incompatibles avec bge-m3)

## Références

- docs/roadmap-production.md P1
