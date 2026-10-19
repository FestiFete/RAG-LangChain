# ADR-0021 — Objectif de production : démo publique, budget inférieur à 30 € par mois

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Le prototype doit devenir un service accessible publiquement (lien LinkedIn), en respectant le AWS Well-Architected Framework, dont les piliers sont en tension.

## Décision

Cible : **démo publique de portfolio**, trafic faible et irrégulier, **budget < 20-30 €/mois**, une seule région ; priorités : sécurité (abus, coûts) et optimisation des coûts.

## Options écartées

| Option | Raison |
|---|---|
| Outil interne authentifié | autre besoin ; version ultérieure possible |
| Service critique multi-régions | plusieurs centaines d'euros par mois |

## Conséquences

- + Architecture serverless à l'usage, ~0 € au repos
- - Pas d'engagement de disponibilité ; démarrages à froid acceptés

## Références

- docs/roadmap-production.md
