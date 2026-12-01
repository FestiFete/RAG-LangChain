# ADR-0080 — L'agent sur AgentCore Runtime : dépôt, rôle, Runtime et endpoint « live »

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0075, ADR-0076, ADR-0079) | 2026-10-23 | Migration AgentCore (P8.5c) |

## Contexte

L'agent tient le contrat HTTP du Runtime dans un conteneur ARM64 (ADR-0079) et découvre ses outils dans la Gateway (ADR-0078). La Gateway accepte d'avance le rôle `rag-<env>-runtime` (politique de ressource, ADR-0075 ; Cedar, ADR-0076). Il restait à déployer : une image dans ECR, un rôle d'exécution, le Runtime, et un moyen de revenir en arrière. Bedrock est suspendu : la réponse finale ne peut pas aboutir, mais tout ce qui la précède se vérifie.

## Décision

- **Un dépôt ECR `rag-agent`** (couche `shared`), mêmes règles que `rag-api` (étiquettes immuables, analyse à l'envoi, KMS), **sans politique de dépôt** : le Runtime tire l'image avec son propre rôle, qui ne peut lire que ce dépôt. Le module `container-registry` rend cette politique facultative (`moved` sans recréation pour `rag-api`). `scripts/push-image.sh runtime` construit `Dockerfile.runtime`.
- **Module `agent-runtime`** :
  - **rôle d'exécution** `rag-<env>-runtime` (le nom réservé par la Gateway) : confiance limitée à un Runtime de ce compte nommé `rag_<env>_agent-*` (*confused deputy*) ; droits : lire son image (et le jeton ECR), créer et écrire ses journaux (`/aws/bedrock-agentcore/runtimes/<nom>-*`), `bedrock:InvokeModel` par le profil `eu.` seulement, `InvokeGateway` sur cette Gateway ; limite de permissions de la CI (qui gagne `RuntimeOwnLogs`, `PullProjectImages`, `GetRegistryToken`) ; pas de X-Ray ni de métriques (P8.8), pas de jeton d'identité de charge de travail (rôle lié au service, géré par AWS) ;
  - **attente de 20 s** après tout changement du rôle (cohérence différée d'IAM, ADR-0074, ADR-0076) ;
  - **Runtime** `rag_<env>_agent` : image **par empreinte**, réseau `PUBLIC`, protocole `HTTP`, sessions arrêtées après **300 s** d'inactivité et **1 h** au plus (facturation tant que la microVM vit ; démarrage en ~1 s) ;
  - **endpoint `live`** : la dernière version par défaut, une version précise avec `endpoint_version` (retour arrière, comme l'alias `live` de la Lambda, ADR-0065). L'endpoint `DEFAULT`, créé par AgentCore, suit toujours la dernière version.
- **Couche `agent`** (`layers/agent`, `envs/dev/agent`) : lit les contrats `agent-registry`, `gateway`, `ci` ; `image_tag` dans `terraform.tfvars` (GitOps, comme `app`) ; publie `/rag/<env>/agent/{runtime-id,runtime-arn,endpoint-name,endpoint-arn,role-name}` pour le BFF (P8.6). Appliquée à la main (la CI ne gère que les rôles `rag-*-api`), plan dans la CI ; `env.sh` la place entre `gateway` et `edge`.
- **`scripts/invoke_runtime.py`** : `InvokeAgentRuntime` sur l'endpoint `live`, une session de 38 caractères (minimum 33), et la réponse ou l'erreur affichée telle quelle.
- **Image** : `USER 10001` numérique (un nom peut faire échouer le montage de l'image par le Runtime).

## Constaté

| Essai | Résultat |
|---|---|
| `push-image.sh runtime` | 15 s ; 105 Mo compressés dans ECR (475 Mo décompressés) |
| `apply` de `envs/dev/agent` | rôle, attente de 20 s, Runtime en 22 s, endpoint `live` en 3 s ; **version 1** |
| MMDSv2 (exigé depuis juin 2026, absent de Terraform et de CloudFormation) | `requireMMDSV2: true` **d'office** sur un Runtime neuf |
| `invoke_runtime.py dev "Que dit l'article 89 ?"` | **424 `RuntimeClientError`** « Received error (503) from runtime », en 7,7 s (2,2 s dans le conteneur : ~5 s de démarrage à froid) |
| Gateway, sans rien retoucher | Cedar : `AllowDecisions` = 1 (mode `ENFORCE`) : le rôle du Runtime est accepté par la politique de ressource ET par Cedar |
| Journaux | groupes `…-DEFAULT` et `…-live`, flux `[runtime-logs]<uuid>`, `otel-rt-logs`, `spans` ; nos lignes JSON (`upstream_unavailable`, `reason: paused`) et celles du SDK (avec `sessionId`) ; **conservation : jamais expirée** |
| Plans `envs/dev/agent` et `shared` après application | vides |

## Options écartées

| Option | Raison |
|---|---|
| Réutiliser le dépôt `rag-api` | Deux images différentes (base Lambda, base Python) sous les mêmes règles de cycle de vie : les 10 images gardées se partageraient |
| Code depuis S3 (`code_configuration`) | Ni empreinte d'image, ni analyse de vulnérabilités, ni le même artefact testé en local (ADR-0079) |
| Réseau `VPC` | NAT ~32 $/mois pour atteindre Bedrock et la Gateway (ADR-0070) |
| Droits du rôle tels que la documentation AWS les donne (`repository/*`, `bedrock:*` sur `foundation-model/*`, X-Ray, métriques, jetons d'identité) | Plus larges que nos besoins ; l'observabilité vient en P8.8 |
| Délai d'inactivité par défaut (900 s) | Facturé sans travail ; le démarrage à froid du conteneur est court |
| Créer les groupes de journaux dans Terraform | Créés par le Runtime à la création du Runtime et de l'endpoint : Terraform arriverait après (« already exists ») |

## Conséquences

- + La chaîne d'identité réservée en P8.3 et P8.4 fonctionne sans retouche : Runtime → IAM → Cedar → Lambda.
- + Retour arrière en une variable (`endpoint_version`), chaque version désignant une image par empreinte.
- + Rien au repos : le Runtime n'est facturé que pendant les sessions (300 s au plus après la dernière question).
- − **Un code d'erreur non 2xx du conteneur devient un 424** : le corps (message pour le visiteur) et `Retry-After` sont perdus. Le BFF (P8.6) devra soit recevoir une enveloppe 200 `{status, error, retry_after}` du Runtime, soit retrouver le code dans le message « Received error (NNN) ».
- − Les groupes de journaux du Runtime n'expirent jamais : à régler en P8.8 (conservation, éventuellement par import ou par script).
- − Le démarrage à froid vu de l'appelant (~5 s) s'ajoute à la première question d'une session.
- − Le rôle `rag-<env>-runtime` n'est pas encore couvert par le coupe-circuit budgétaire, comme `rag-*-tools` (P8.11).
