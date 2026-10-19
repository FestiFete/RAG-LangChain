# ADR-0033 — Version déployée : agent à outils sur le découpage par article

| Statut | Date | Phase |
|---|---|---|
| Accepté (à confirmer avec Bedrock) | 2026-10-19 | Production |

## Contexte

Meilleure configuration mesurée : fidélité 1.000, mots-clés 0.923, recherche et citations 100 %.

## Décision

Déployer **`tool_agent`** (premier appel imposé, outils `search_constitution` et `get_article`) sur le découpage par article ; **ré-évaluer avec les modèles Bedrock** avant la mise en ligne.

## Options écartées

| Option | Raison |
|---|---|
| V1 (chaîne LCEL) | la plus rapide, fidélité 0.923 |
| V3 graphe correctif | fidélité 0.923, 3× plus lent |

## Conséquences

- + Meilleure qualité mesurée ; décomposition des questions composées
- - Comportement plus variable qu'un flux fixe : surveiller via LangFuse

## Références

- APPRENTISSAGE.md §19
