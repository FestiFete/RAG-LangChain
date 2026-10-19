# ADR-0026 — Défense en profondeur contre les abus et l'emballement des coûts

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Chaque question publique déclenche des appels Bedrock facturés : un script ou un partage viral peut faire exploser la facture.

## Décision

Cinq couches : (1) **CloudFront + WAF** (limitation par IP sur 5 min, règles managées ; forfait gratuit CloudFront si le compte est éligible), (2) **origine verrouillée** (OAC), (3) **plafond d'exécutions simultanées** Lambda, (4) **limites dans le code** (longueur de question, appels d'outils, tokens), (5) **AWS Budgets + alarmes CloudWatch**.

## Options écartées

| Option | Raison |
|---|---|
| Protection minimale | limitation globale seulement |
| Authentification Cognito | frein majeur pour une démo publique |

## Conséquences

- + Facture Bedrock bornée mécaniquement ; 0 € avec le forfait gratuit (≈ 7 € sinon)
- - Le forfait gratuit exclut les comptes encore sous l'offre gratuite AWS

## Références

- docs/roadmap-production.md P4-P5
