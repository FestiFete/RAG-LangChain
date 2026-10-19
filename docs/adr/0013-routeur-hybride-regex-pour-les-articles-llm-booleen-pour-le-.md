# ADR-0013 — Routeur hybride : regex pour les articles, LLM booléen pour le hors-sujet

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | V3 |

## Contexte

La reformulation hallucinait le contenu des articles cités par numéro, et la question hors sujet déclenchait ~10 appels LLM. Un routeur LLM unique classait mal (catégories chevauchantes) et inventait des numéros d'article.

## Décision

`route_question` : **regex** `ARTICLE_REFERENCE` (« article 49 », « le 49.3 ») → recherche exacte ; sinon **LLM** avec choix fermé `on_topic: bool` → hors sujet refusé immédiatement.

## Options écartées

| Option | Raison |
|---|---|
| Un LLM qui fait tout | catégories chevauchantes, numéros hallucinés, générations sans fin |
| Reformulation seule | ne peut pas inventer une connaissance que le modèle n'a pas |

## Conséquences

- + Code pour le déterministe, LLM pour la compréhension
- + Hors sujet refusé en 0 s
- - Regex limitée aux formes prévues

## Références

- APPRENTISSAGE.md §11
