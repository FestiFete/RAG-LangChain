# ADR-0028 — Environnements dev et prod dans un compte, compte paramétré

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

AWS recommande un compte par environnement ; c'est beaucoup de mise en place pour une démo.

## Décision

**Un compte, deux environnements** (états et préfixes séparés), le compte et la région étant de simples **paramètres** : le passage à AWS Organizations ne demandera aucune réécriture.

## Options écartées

| Option | Raison |
|---|---|
| Un seul environnement | tests en production |
| Multi-comptes immédiat | Organizations, Identity Center, rôles inter-comptes |

## Conséquences

- + Vraie séparation des déploiements à moindre coût
- - Isolation seulement logique (une permission trop large toucherait les deux)

## Références

- docs/roadmap-production.md P7
