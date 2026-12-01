# ADR-0094 — Profils d'inférence d'application étiquetés, pour le coût de Bedrock

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0022, ADR-0037, ADR-0038, ADR-0093) | 2026-11-30 | Reconstruction (C1b) |

## Contexte

Les étiquettes de répartition des coûts (`Project`, `Environment`, `Component`) sont actives depuis l'ADR-0093, et un moniteur d'anomalies surveille `Project = rag`. Mais Bedrock, le premier poste de dépense, était appelé par des **profils d'inférence système** (`eu.anthropic.claude-haiku-4-5-…`, `eu.cohere.embed-v4:0`). Ces profils appartiennent à AWS : on ne peut pas les étiqueter, et leur coût n'apparaît sous aucune étiquette. Le moniteur du projet ne l'aurait pas vu, et Cost Explorer ne pouvait pas répartir la dépense Bedrock entre dev et prod.

Bedrock propose pour cela les **profils d'inférence d'application** : un profil créé dans le compte, qui enveloppe un profil système (même modèle, mêmes régions) et porte des étiquettes (décision Q32).

## Décision

1. **Un profil d'application par usage et par environnement**, créé par la couche qui l'utilise, avec les étiquettes de la couche :
   - `rag-<env>-llm` (couche `agent`) enveloppe le profil de génération `eu.anthropic.claude-haiku-4-5-20251001-v1:0` ;
   - `rag-<env>-embedding` (couche `tools`) enveloppe le profil d'embedding lu dans le contrat de `data` (`eu.cohere.embed-v4:0`).
2. **L'agent reçoit l'ARN du profil** (`RAG_LLM_MODEL`) **et le modèle qu'il enveloppe** (`RAG_LLM_BASE_MODEL`). LangChain (`ChatBedrockConverse`) exige le fournisseur quand on lui passe un ARN, et lit le modèle pour connaître ses capacités. Sans `RAG_LLM_BASE_MODEL`, il appellerait `GetInferenceProfile` à chaque démarrage de microVM : un appel réseau et un droit IAM de plus.
3. **Les outils reçoivent l'ARN** (`RAG_EMBEDDING_MODEL`) : la requête d'embedding a un format fixe (Cohere), et `InvokeModel` accepte un ARN.
4. **Droits IAM** : chaque rôle peut appeler les **deux** profils (d'application et système), et le modèle de fondation dans les régions `eu-*` seulement à travers l'un d'eux (condition `bedrock:InferenceProfileArn`). La documentation ne dit pas clairement si Bedrock contrôle aussi le profil système enveloppé ; garder les deux est sûr. La limite de permissions autorisait déjà `application-inference-profile/*`.
5. **L'ingestion** (hors ligne, rare) garde le profil système : son coût, quelques centimes par réindexation, reste sans étiquette.

## Options écartées

| Option | Raison |
|---|---|
| Moniteur d'anomalies sur les étiquettes, sans Bedrock (le moniteur AWS par défaut le couvre) | Choix écarté au point Q32 : pas de coût Bedrock par environnement, et le moniteur du projet manquerait son premier poste |
| Un seul profil partagé par dev et prod | Il ne distinguerait pas les environnements, ce qui était le but |
| Laisser LangChain lire le modèle par `GetInferenceProfile` | Un appel réseau à chaque démarrage de microVM (déjà ~10 s), et un droit IAM de plus |
| Retirer le droit sur le profil système | Pas de garantie documentée que Bedrock ne le contrôle pas ; à retenter plus tard, si utile |

## Conséquences

- + Le coût de la génération et des embeddings apparaît dans Cost Explorer par environnement et par composant, et entre dans le moniteur d'anomalies du projet
- + Aucun changement de modèle, de région ni de prix : le profil d'application route comme le profil système
- - Une variable de plus pour l'agent (`RAG_LLM_BASE_MODEL`), vérifiée au démarrage : un ARN sans elle est refusé
- - Les étiquettes ne valent qu'à partir de leur activation : la dépense passée reste sans étiquette

## Références

- ADR-0093 (étiquettes et moniteur), ADR-0037 et ADR-0038 (modèles), ADR-0030 (régions européennes)
- `src/rag_app/providers.py` (`application_profile`), `tests/test_providers.py`
- `infra/layers/agent/main.tf`, `infra/layers/tools/main.tf`, `infra/modules/rag-tools`
