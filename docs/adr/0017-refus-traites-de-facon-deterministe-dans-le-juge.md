# ADR-0017 — Refus traités de façon déterministe dans le juge

| Statut | Date | Phase |
|---|---|---|
| Accepté, modifié par ADR-0038 (comparaison exacte) | 2026-10-15 | V4 |

## Contexte

Le juge notait « infidèles » des refus (« Je ne sais pas… ») accompagnés d'un contexte partiellement pertinent.

## Décision

`is_refusal()` : une réponse qui commence par « Je ne sais pas » est fidèle sans appel au LLM ; méta-évaluation enrichie de cas réels et de **garde-fous** (« indirect », « six ans »).

## Options écartées

| Option | Raison |
|---|---|
| Ajuster seulement le prompt | moins fiable qu'une règle de code |

## Conséquences

- + Méta-évaluation 12/15, garde-fous détectés
- - Dépend du libellé exact du message de refus

## Références

- APPRENTISSAGE.md §16
