# ADR-0038 — Modèle de génération : Claude Haiku 4.5 via profil `eu.`

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0022, ADR-0033) | 2026-10-19 | Production (P1.3) |

## Contexte

Les modèles Claude 5.5 sont indisponibles pour le compte (« not available for this account ») ; le formulaire de cas d'usage Anthropic, obligatoire pour **tous** les modèles Claude sur Bedrock, a été soumis par le propriétaire (particulier, projet d'apprentissage). Candidats accessibles : Claude Haiku 4.5 et Claude Sonnet 4.6 (profils `eu.`), comparés à qwen3:8b (référence locale) avec le même agent (`rag_app`), le même jeu de référence et le même juge de fidélité. Embeddings : Cohere Embed v4 (ADR-0037) pour Bedrock, bge-m3 pour qwen3:8b.

## Mesures (13 questions ; tarifs API AWS Pricing, eu-west-3, profil géographique)

| Modèle | Recherche | Mots-clés | Citations | Fidélité | Latence médiane | Tokens/question (entrée/sortie) | Coût / 1000 questions |
|---|---|---|---|---|---|---|---|
| qwen3:8b (local) | 11/11 | 12/13 | 11/11 | 13/13 | 4.1 s | 1371 / 49 | — (non déployable) |
| **Claude Haiku 4.5** | 11/11 | **13/13** | 10/10 | **13/13** | **1.7 s** | 1994 / 82 | **2.65 $** |
| Claude Sonnet 4.6 | 11/11 | 13/13 | 11/11 | 11/13 | 2.1 s | 1895 / 149 | 8.71 $ |

Tarifs : Haiku 4.5 1.10 $ / 5.50 $ par million de tokens (entrée/sortie), Sonnet 4.6 3.30 $ / 16.50 $, Cohere Embed v4 0.12 $.

## Décision

**`eu.anthropic.claude-haiku-4-5-20251001-v1:0`** pour l'agent en production, avec deux corrections apportées pendant la mesure :

1. **Prompt de production** : ajout de « N'ajoute aucune information absente des extraits, même exacte : ni date, ni historique, ni interprétation. » (Sonnet et Haiku ajoutaient « depuis la révision de 2024 / de 2000 », tirés de leur mémoire.)
2. **Règle des refus du juge** (modifie ADR-0017) : seule une réponse **exactement** égale au message de refus est fidèle d'office. L'ancienne règle (`startswith("Je ne sais pas")`) laissait passer une réponse qui commençait par le refus puis ajoutait un fait extérieur.

## Options écartées

| Option | Raison |
|---|---|
| Claude Sonnet 4.6 | 3.3× plus cher, réponses 1.8× plus longues, tendance à compléter avec ses connaissances (2 infidélités) |
| Claude Haiku / Sonnet 5.5 | Indisponibles pour le compte à ce jour |
| Modèles sans formulaire (Amazon Nova, Mistral) | Non mesurés ; Claude retenu pour son aisance avec les outils |

## Conséquences

- + Meilleur compromis mesuré : qualité maximale sur le jeu de référence, 1.7 s par question, ~0.003 $ par question (le budget de 20-30 €/mois couvre des milliers de questions)
- + Le modèle n'est qu'une variable (`RAG_LLM_MODEL`) : passer à un modèle 5.5 quand il sera accessible ne demandera qu'une ré-évaluation
- - Dépend du formulaire Anthropic (fait) ; le jeu de 13 questions reste petit : à enrichir avec les questions réelles (LangFuse)

## Références

- APPRENTISSAGE.md §24 ; `compare_models.py`
