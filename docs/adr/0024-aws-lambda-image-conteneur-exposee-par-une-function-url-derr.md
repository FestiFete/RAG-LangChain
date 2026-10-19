# ADR-0024 — AWS Lambda (image conteneur) exposée par une Function URL derrière CloudFront (OAC)

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Le code LangGraph doit être exposé en HTTPS, à coût nul au repos. Avec CloudFront et WAF en façade, API Gateway devenait redondant.

## Décision

**Lambda** (image conteneur Python 3.13) avec **Function URL** en authentification IAM, appelée uniquement par **CloudFront via OAC** ; plafond d'exécutions simultanées.

## Options écartées

| Option | Raison |
|---|---|
| Lambda + API Gateway HTTP API | redondant avec CloudFront/WAF ; un composant de plus |
| ECS Fargate + ALB | ≈ 25-40 €/mois fixes |
| Bedrock AgentCore Runtime | authentification obligatoire : intermédiaire nécessaire pour une démo publique |

## Conséquences

- + ~0 € au repos, multi-AZ managé, streaming possible, origine verrouillée
- - Démarrage à froid de quelques secondes
- - POST via OAC : le navigateur doit envoyer l'empreinte SHA-256 du corps

## Références

- docs/roadmap-production.md P3
