# ADR-0026 — Défense en profondeur contre les abus et l'emballement des coûts

| Statut | Date | Phase |
|---|---|---|
| Accepté (précisé par ADR-0043) | 2026-10-19 | Production |

## Contexte

Chaque question publique déclenche des appels Bedrock facturés : un script ou un partage viral peut faire exploser la facture.

## Décision

Cinq couches : (1) **CloudFront + WAF** (limitation par IP sur 5 min, règles managées ; forfait gratuit CloudFront si le compte est éligible), (2) **origine verrouillée** (OAC), (3) **plafond d'exécutions simultanées** Lambda, (4) **limites dans le code** (longueur de question, appels d'outils, tokens), (5) **AWS Budgets + alarmes CloudWatch**, (6) **coupe-circuit budgétaire** : une *AWS Budgets Action* attache automatiquement une politique IAM interdisant Bedrock au rôle de la Lambda au-delà d'un seuil (ajout du 2026-10-19).

**Plafond d'exécutions (couche 3)** : réservation de **2 en prod, 1 en dev**. Le compte, récent, est limité à 10 exécutions simultanées, et AWS impose d'en laisser 10 non réservées : une **demande d'augmentation de quota** sera soumise après la vérification du compte. En attendant, la limite de 10 du compte joue le rôle d'un plafond grossier. *Précision (P3.1) : Service Quotas refuse toute valeur inférieure à la valeur par défaut (1000) ; le retour à 1000 passe par un ticket au support, la réservation est différée (ADR-0043).*

## Options écartées

| Option | Raison |
|---|---|
| Protection minimale | limitation globale seulement |
| Authentification Cognito | frein majeur pour une démo publique |

## Conséquences

- + Facture Bedrock bornée mécaniquement ; 0 € avec le forfait gratuit (≈ 7 € sinon)
- + Le coupe-circuit budgétaire arrête la dépense même si toutes les autres couches cèdent
- - Le forfait gratuit exclut les comptes encore sous l'offre gratuite AWS (le compte est `PAID` : éligible)
- - La couche 3 dépend d'une augmentation de quota Lambda

## Références

- docs/roadmap-production.md P4-P5
