# ADR-0025 — Interface : page statique sur S3, servie par CloudFront

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Une démo grand public a besoin d'une page web ; Streamlit nécessite un serveur permanent incompatible avec Lambda.

## Décision

Page **HTML/JS statique** dans un bucket S3 **privé** (OAC), même distribution CloudFront que l'API (`/api/*`) : aucun CORS.

## Options écartées

| Option | Raison |
|---|---|
| Streamlit | serveur permanent, ≥ 25 €/mois |
| API seule | inutilisable pour une démo |

## Conséquences

- + ~0 €, CDN mondial, point d'entrée unique
- - Interface volontairement simple ; mémoire de conversation reportée

## Références

- docs/roadmap-production.md P4
