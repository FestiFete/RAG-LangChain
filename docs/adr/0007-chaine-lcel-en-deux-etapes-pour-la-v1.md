# ADR-0007 — Chaîne LCEL en deux étapes pour la V1

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V1 |

## Contexte

Première version : un flux fixe question → recherche → génération, simple et lisible.

## Décision

Chaîne **LCEL** `{context: retriever | format_docs, question} | prompt | llm | StrOutputParser()`, prompt « contexte uniquement, refus explicite, citation des pages ».

## Options écartées

| Option | Raison |
|---|---|
| RAG agentique d'emblée | plus lent, imprévisible ; reporté en V3 |

## Conséquences

- + Chaque étape visible ; base de comparaison des versions suivantes
- - Aucune décision possible (pas de condition ni de boucle)

## Références

- APPRENTISSAGE.md §6
- Tag v1
