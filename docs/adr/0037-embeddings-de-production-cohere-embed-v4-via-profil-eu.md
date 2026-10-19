# ADR-0037 — Embeddings de production : Cohere Embed v4 via profil `eu.`

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0022) | 2026-10-19 | Production (P1.2) |

## Contexte

ADR-0022 laissait le choix du modèle d'embedding Bedrock « à départager par la mesure ». Le modèle choisi engage la production : changer de modèle impose de ré-indexer. Sur le jeu de référence (11 questions), les quatre candidats étaient à égalité (plafond) ; un **jeu de recherche difficile** de 17 questions (paraphrases éloignées, 5 questions en anglais, articles attendus vérifiés automatiquement) a été construit pour les départager.

## Mesures (recherche seule, découpage par article, k = 4)

| Modèle | Hit@1 | Hit@4 | MRR | Latence médiane | Entrée max |
|---|---|---|---|---|---|
| bge-m3 (Ollama, référence locale) | 10/17 | 16/17 | 0.75 | 18 ms | — |
| Amazon Titan Text Embeddings V2 | 11/17 | 14/17 | 0.73 | 86 ms | 8 192 tokens |
| Cohere Embed Multilingual v3 | 14/17 | 17/17 | 0.90 | 145 ms | 512 tokens (2 articles tronqués) |
| **Cohere Embed v4 (`eu.`)** | **14/17** | **17/17** | **0.91** | 200 ms | 128 000 tokens |

## Décision

**`eu.cohere.embed-v4:0`** (1536 dimensions), en production comme pour les mesures Bedrock.

## Options écartées

| Option | Raison |
|---|---|
| Titan Text Embeddings V2 | Nettement moins bon sur les paraphrases et l'anglais (Hit@4 14/17) |
| Cohere Embed Multilingual v3 | Qualité équivalente, mais entrée limitée à 512 tokens : les articles longs sont tronqués et le découpage serait contraint ; génération plus ancienne |

## Conséquences

- + Meilleure recherche mesurée, aucune contrainte de taille de chunk, génération actuelle
- + Données dans l'UE (profil géographique `eu.`, ADR-0030)
- - +55 ms par question face à Cohere v3 (négligeable devant la génération)
- - IAM : la politique de la Lambda doit autoriser **à la fois** l'ARN du profil d'inférence (`arn:aws:bedrock:eu-west-3:<compte>:inference-profile/eu.cohere.embed-v4:0`) **et** l'ARN du modèle dans toutes les régions du profil (`arn:aws:bedrock:*::foundation-model/cohere.embed-v4:0`)
- - Index S3 Vectors en 1536 dimensions (la dimension de l'index doit correspondre à celle du modèle)

## Références

- APPRENTISSAGE.md §23 ; `compare_embeddings.py`, `retrieval_hard.json`
