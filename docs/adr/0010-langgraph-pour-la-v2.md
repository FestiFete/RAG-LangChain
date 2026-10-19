# ADR-0010 — LangGraph pour la V2

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V2 |

## Contexte

Préparer les décisions et boucles de la V3 en apprenant d'abord les concepts sur un flux connu.

## Décision

Réécrire le même RAG en graphe **LangGraph** : `RAGState` (TypedDict), nœuds `retrieve → generate → add_sources`.

## Options écartées

| Option | Raison |
|---|---|
| Rester en LCEL | ne permet ni condition ni boucle ni état inspectable |

## Conséquences

- + État partagé, exécution pas à pas (`stream_mode="updates"`), schéma Mermaid
- - Plus verbeux que LCEL pour un flux linéaire
- - Un nœud non relié est ignoré sans erreur ; une clé renvoyée remplace l'ancienne valeur

## Références

- APPRENTISSAGE.md §8
- Tag v2
