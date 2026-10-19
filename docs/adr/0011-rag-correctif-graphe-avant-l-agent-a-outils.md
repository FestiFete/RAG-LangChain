# ADR-0011 — RAG correctif (graphe) avant l'agent à outils

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-14 | V3 |

## Contexte

Deux architectures agentiques possibles : un graphe dont les décisions sont dessinées par le développeur, ou un agent ReAct où le LLM décide de tout.

## Décision

Construire d'abord un **graphe correctif** (retrieve → grade → generate | rewrite ↺ | give_up), puis l'agent à outils en contraste (ADR-0014).

## Options écartées

| Option | Raison |
|---|---|
| Agent à outils d'emblée | moins prévisible, dépend du tool calling du modèle |

## Conséquences

- + Décisions visibles et testables ; arêtes conditionnelles, boucle avec garde-fou (`MAX_REWRITES`)
- - 3× plus lent que la V1 (un appel LLM par chunk pour le correcteur)

## Références

- APPRENTISSAGE.md §9-12
- Tag v3
