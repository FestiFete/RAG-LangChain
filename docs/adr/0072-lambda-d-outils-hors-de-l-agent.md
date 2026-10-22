# ADR-0072 — Une Lambda d'outils hors de l'agent, en zip, sans LangChain

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070 ; corrige en partie REL-F1) | 2026-10-22 | Migration AgentCore (P8.1) |

## Contexte

L'agent de la Lambda `rag-*-api` porte ses outils (`search_constitution`, `get_article`) en fermetures LangGraph sur `rag_app.store`. Pour la cible AgentCore (ADR-0070), les outils passent derrière une **Gateway MCP** (P8.2), que n'importe quel agent pourra appeler. Ils doivent donc vivre à part.

Le défaut relevé par l'audit (REL-F1) : `get_article` cherche « ARTICLE N » **par similarité**, avec un filtre. Il lui faut donc un embedding, donc Bedrock. Bedrock suspendu, même une question qui cite un numéro d'article échoue.

Ce que montre l'index dev : les clés sont déterministes (`rag_app.store.vector_id`), par exemple `constitution-de-1958--article-49--alineas-1-4`. Le découpage en alinéas n'est pas connu à l'avance, mais le **préfixe** de l'article, lui, l'est.

## Décision

- **Nouveau paquet `src/rag_tools/`**, avec la bibliothèque standard et boto3 seulement : ni LangChain, ni image. Le paquet est **zippé par Terraform** au moment du plan (`archive_file`) : chaque `.py` est écrit explicitement et le mode est fixé, donc le zip est **reproductible** (même empreinte d'une machine à l'autre).
- **`get_article`** liste les clés (`ListVectors`, sans données ni métadonnées, gardées 5 minutes en mémoire), retient celles de préfixe `constitution-de-1958--article-<n>--alineas-`, puis les lit (`GetVectors`). Le séparateur fait partie du préfixe, si bien que l'article 4 ne capture pas le 49. **Aucun appel à Bedrock.** Si « 49-3 » n'existe pas, l'outil essaie « 49 », comme avant.
- **`search_constitution`** envoie **la même requête d'embedding que l'ingestion** (`input_type: search_query`, sauts de ligne remplacés, norme 1 ; vérifié contre `langchain_aws`), puis `QueryVectors` avec un suréchantillonnage ×2.
- **Format d'une cible Lambda de Gateway** dès maintenant : les arguments arrivent comme événement, et le nom de l'outil dans `client_context.custom.bedrockAgentCoreToolName` (`<cible>___<outil>`). `scripts/call_tool.py` appelle la Lambda **exactement ainsi** : on teste le chemin de la Gateway avant qu'elle existe.
- **Arguments venus d'un LLM = entrée non fiable**. Numéro au format `^\d{1,3}([.-]\d{1,2})?$` (après normalisation de « premier » et « 1er ») ; requête de 1 à 500 caractères. Un refus renvoie `{"error": …}` pour que l'agent corrige son appel ; une panne d'un service amont lève une exception, que la Gateway signalera.
- **Rôle `rag-<env>-tools`** : journaux, `ListVectors`, `GetVectors` et `QueryVectors` sur **cet** index, embedding par le profil `eu.` seulement ; *confused deputy* ; limite de permissions de la CI. La limite gagne `s3vectors:ListVectors`, en lecture seule (couche `shared`).
- **Journaux** : outil, nombre d'extraits et durée. Ni la requête, ni le texte.
- **Nouvelle couche `tools`** (`infra/layers/tools`, `infra/envs/dev/tools`), contrat `/rag/dev/tools/*` pour la Gateway, plan dans la CI ; 2 exécutions réservées. Première application **à la main** ; `deploy-dev` ne l'applique pas encore, car la CI ne gère que les rôles `rag-*-api`.

## Options écartées

| Option | Raison |
|---|---|
| Même image que l'agent, autre gestionnaire | Démarrage à froid de plusieurs secondes pour 2 appels d'API ; les outils resteraient liés à LangChain, à l'inverse du but |
| `QueryVectors` filtré avec un vecteur constant (sans embedding) | Recherche approximative : rien ne garantit que tous les chunks de l'article reviennent ; la lecture par clé est exacte |
| Table « article → clés » écrite à l'ingestion | Une seconde source de vérité à tenir à jour ; 146 clés se listent en un appel |
| Embarquer boto3 dans le zip | Le runtime Python 3.13 le fournit ; à réévaluer si une API manque (la première invocation de `get_article` le vérifie) |
| Ouvrir tout de suite `rag-*-tools` à la CI | Le coupe-circuit budgétaire (couche `account`) ne couvre que les rôles `rag-*-api` ; il faut d'abord l'étendre (P8.11) |

## Conséquences

- + `get_article` fonctionne **même Bedrock suspendu** : c'est la première brique de la migration vérifiable de bout en bout.
- + Paquet de 12 Kio, démarrage à froid court ; le plan ne change que si le code change.
- + Le nom des outils, leur description et leur schéma (`TOOL_SCHEMAS`) sont prêts pour la cible Gateway.
- - Logique en double avec `rag_app.store` (normalisation des numéros) jusqu'à P8.5, où l'agent n'appellera plus que la Gateway.
- - Le rôle `rag-dev-tools` peut appeler le modèle d'embedding **sans être couvert par le coupe-circuit**. C'est un risque faible : pas d'entrée publique, 2 exécutions au plus, environ 0,12 $ par million de tokens. Il sera fermé en P8.11.
- - Une ré-indexation n'est visible par `get_article` qu'après 5 minutes au plus (durée de vie de la liste des clés).

## Références

- APPRENTISSAGE.md §62 ; ADR-0060, ADR-0064, ADR-0070 ; audit REL-F1 ; [cibles Lambda de la Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-add-target-lambda.html)
