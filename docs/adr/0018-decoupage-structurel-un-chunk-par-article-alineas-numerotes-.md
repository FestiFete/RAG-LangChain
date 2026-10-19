# ADR-0018 — Découpage structurel : un chunk par article, alinéas numérotés (pymupdf4llm)

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-15 | Piste 1 |

## Contexte

pypdf perd les paragraphes ; le juge ne peut pas vérifier « alinéa 3 » ; les chunks mélangent des articles.

## Décision

`article_loader.py` : Markdown via **pymupdf4llm**, un chunk par article avec en-tête (texte, titre, article) et `[alinéa N]`, découpe entre alinéas au-delà de 2000 caractères avec en-tête répété ; métadonnées `texte`, `titre`, `article`, `pages`, `alineas` ; collection `constitution_articles` (146 chunks).

## Options écartées

| Option | Raison |
|---|---|
| Article avec pypdf | alinéas invisibles |
| Un chunk par alinéa | chunks sans contexte |

## Conséquences

- + Contexte propre, citations à l'alinéa, fidélité de l'agent 0.769 → 1.000
- - Recherche inchangée (91 %) ; dépendance pymupdf4llm (AGPL)

## Références

- APPRENTISSAGE.md §17, §19
