# ADR-0032 — Nom de domaine : adresse CloudFront par défaut

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Un domaine personnalisé exige Route 53 (ou un registrar) et un certificat ACM en us-east-1.

## Décision

Utiliser l'adresse **`xxxx.cloudfront.net`** ; un module `domain/` pourra être ajouté plus tard.

## Options écartées

| Option | Raison |
|---|---|
| Domaine personnalisé immédiat | coût et étapes supplémentaires sans valeur pour la démo |

## Conséquences

- + Zéro configuration DNS
- - URL moins mémorisable

## Références

- —
