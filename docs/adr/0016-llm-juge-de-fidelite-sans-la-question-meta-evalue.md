# ADR-0016 — LLM juge de fidélité sans la question, méta-évalué

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | V4 |

## Contexte

Les métriques par règles ne détectaient pas une réponse contredisant son contexte. Le juge disponible est qwen3:8b, le même modèle que le générateur.

## Décision

Juge `faithful: bool` qui reçoit **le contexte et la réponse, sans la question** (pour neutraliser le cadrage d'une fausse prémisse), avec réflexion et repli sans réflexion ; **méta-évaluation** sur `judge_cases.json`.

## Options écartées

| Option | Raison |
|---|---|
| Autre modèle local plus petit | plus faible, mémoire insuffisante |
| Juge via API (Claude) | réservé si la méta-évaluation échoue |

## Conséquences

- + Détecte la fausse prémisse acceptée par l'agent
- - Indulgent sur les substitutions de termes ; boucles de réflexion sur les cas ambigus

## Références

- APPRENTISSAGE.md §16
