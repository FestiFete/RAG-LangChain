# ADR-0023 — Amazon S3 Vectors comme base vectorielle

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

146 chunks, corpus rarement modifié, filtres de métadonnées nécessaires (`lookup_article`).

## Décision

**Amazon S3 Vectors** (GA depuis décembre 2025), intégration LangChain `AmazonS3Vectors` (`langchain-aws`).

## Options écartées

| Option | Raison |
|---|---|
| Index embarqué dans l'application | redéploiement à chaque mise à jour |
| Aurora Serverless v2 + pgvector | réveil 10-15 s, VPC |
| OpenSearch Serverless | ≥ 170 €/mois |
| Bedrock Knowledge Bases | remplacerait notre découpage et notre logique |

## Conséquences

- + Serverless, quelques centimes par mois, données séparées du calcul
- - Service récent : vérifier la disponibilité à Paris

## Références

- docs/roadmap-production.md P2
