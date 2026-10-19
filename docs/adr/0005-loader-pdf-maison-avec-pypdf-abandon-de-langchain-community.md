# ADR-0005 — Loader PDF maison avec pypdf (abandon de langchain-community)

| Statut | Date | Phase |
|---|---|---|
| Modifié par ADR-0018 | 2026-10-14 | V1 |

## Contexte

`langchain-community` (qui contient `PyPDFLoader`) est abandonné et affiche un avertissement de dépréciation.

## Décision

Écrire un mini-loader de 10 lignes (`loader.py`) qui produit un `Document` LangChain par page avec `pypdf`.

## Options écartées

| Option | Raison |
|---|---|
| PyPDFLoader (langchain-community) | paquet abandonné |
| langchain-pymupdf4llm | dépendance lourde, non nécessaire à ce stade |

## Conséquences

- + Aucune dépendance obsolète ; pédagogique (un loader = source → `Document`)
- - pypdf coupe chaque ligne : les paragraphes (alinéas) sont perdus (corrigé par ADR-0018)

## Références

- APPRENTISSAGE.md §2
