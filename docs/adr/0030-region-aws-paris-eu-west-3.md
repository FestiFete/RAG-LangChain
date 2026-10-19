# ADR-0030 — Région AWS Paris (eu-west-3)

| Statut | Date | Phase |
|---|---|---|
| Accepté (sous réserve de vérification) | 2026-10-19 | Production |

## Contexte

Public français, données en UE ; embeddings Titan V2 et Cohere Multilingual disponibles à Paris ; Claude via profil d'inférence UE.

## Décision

**eu-west-3**, à confirmer dans le compte (modèles Bedrock, S3 Vectors) ; repli sur eu-west-1 si un service manque. La région est un paramètre.

## Options écartées

| Option | Raison |
|---|---|
| Irlande (eu-west-1) | nouveautés plus tôt, latence légèrement supérieure |
| Francfort (eu-central-1) | aucun avantage particulier |

## Conséquences

- + Latence minimale, données en France/UE
- - Certaines nouveautés arrivent plus tard

## Références

- docs/roadmap-production.md P0
