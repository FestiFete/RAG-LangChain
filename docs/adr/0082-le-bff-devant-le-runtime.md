# ADR-0082 — Le BFF devant le Runtime : une Lambda mince, seul appelant accepté

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0064, ADR-0081) | 2026-10-23 | Migration AgentCore (P8.6b) |

## Contexte

La page publique passe par CloudFront (WAF, forfait) et une Function URL Lambda en `AWS_IAM`, que CloudFront signe (OAC). Le Runtime, lui, exige un appel SigV4 (`InvokeAgentRuntime`) : un navigateur anonyme n'a pas d'identifiants AWS, et CloudFront ne sait pas signer pour AgentCore. L'entrée JWT du Runtime imposerait un fournisseur d'identité (écartée, ADR-0070). Il faut donc, entre CloudFront et le Runtime, un composant qui a une identité AWS, garde le contrat public (`/api/ask`), retraduit l'enveloppe du Runtime (ADR-0081) et conserve le plafond de concurrence (ADR-0043).

## Décision

- **Un BFF neuf, à côté de l'ancienne Lambda d'agent**, qui reste intacte jusqu'à la bascule validée (P8.6c), puis sera retirée à part.
- **`src/rag_bff/handler.py`** (bibliothèque standard et boto3 du runtime Lambda) :
  - routes et contrat de l'ancienne Lambda (`POST /api/ask`, `GET /api/health`, 404, 405) ;
  - contrôles gratuits **avant** le Runtime : taille du corps (4 Kio), JSON, `question` texte non vide ; la longueur et le contenu restent vérifiés par l'agent ;
  - session : l'en-tête `x-session-id` de la page s'il est bien formé (33 à 100 caractères), sinon une session neuve ;
  - `InvokeAgentRuntime` sur l'endpoint `live`, **sans nouvelle tentative** (une question coûte des appels au modèle), délai de lecture = délai de la Lambda − 5 s ;
  - l'enveloppe `{status, …, retry_after}` devient le vrai code HTTP et l'en-tête `Retry-After` ; le `request_id` public est celui du BFF, celui du Runtime est journalisé à côté ;
  - erreurs du service : quota → 503 (60 s), panne → 503 (30 s), délai → 503 (10 s), `RuntimeClientError` (le conteneur lui-même) et `AccessDenied` → 500.
- **Module `bff`** : zip construit au plan, Python 3.13 ARM64, 256 Mo, 30 s, journaux JSON (14 jours), version publiée et alias `live` (qui suit la dernière version), **Function URL `AWS_IAM` sur l'alias** ; rôle `rag-<env>-bff` : ses journaux et `InvokeAgentRuntime` sur le Runtime **et** son endpoint `live`, rien d'autre.
- **Couche `bff`** : lit le contrat `agent` ; publie `/rag/<env>/bff/{function-name,function-arn,function-url,role-name,log-group}`, **les mêmes clés que le contrat `api`** de l'ancienne Lambda : la couche `edge` basculera en lisant l'un ou l'autre. Concurrence réservée : 1 en dev.
- **Politique de ressource du Runtime** (module `agent-runtime`, couche `agent`) : `Deny InvokeAgentRuntime` à tout `aws:PrincipalArn` hors de `rag-<env>-bff` (nom réservé, comme pour la Gateway en ADR-0075). La limite de permissions gagne `InvokeProjectRuntimes`.
- **`scripts/call_bff.py`** : appel signé SigV4 (service `lambda`) de la Function URL, comme le fera CloudFront.

## Constaté

| Essai | Résultat |
|---|---|
| `call_bff.py` « Que dit l'article 89 ? » (Bedrock suspendu) | **HTTP 503**, `Retry-After: 3600`, message du Runtime, `request_id` du BFF ; 4,8 s |
| `call_bff.py` question vide | **HTTP 400** en 0,2 s : Runtime non réveillé |
| `invoke_runtime.py` (administrateur, en direct) | **403** `AccessDeniedException` « … with an explicit deny in a resource-based policy » |
| `curl` non signé sur la Function URL du BFF | **403** |
| Démarrage à froid du BFF | `initDurationMs` 321 ; 94 Mo utilisés sur 256 |
| Plans `shared`, `envs/dev/agent`, `envs/dev/bff` | vides |

Le refus du Runtime **nomme** la politique de ressource ; celui de la Gateway (ADR-0075) restait générique.

## Options écartées

| Option | Raison |
|---|---|
| Navigateur → Runtime directement (entrée JWT) | Un fournisseur d'identité (Cognito) et une connexion, ou des identifiants AWS anonymes dans le navigateur |
| Transformer l'ancienne Lambda en BFF (même fonction, même URL) | Image lourde pour un simple relais, ou passage en zip qui recrée la fonction (et son URL) ; plus de filet de secours pendant la bascule |
| BFF en image de conteneur, ou avec le paquet `rag_app` | LangChain inutile pour relayer ; démarrage à froid plus long |
| Nouvelle tentative sur une erreur du Runtime | Une question peut avoir déjà appelé le modèle : la reposer coûte deux fois |
| Retrouver le code dans le message du 424 | Écarté en ADR-0081 |

## Conséquences

- + Le Runtime n'a plus qu'un appelant possible, et ce rôle ne peut rien faire d'autre ; l'administrateur est refusé en direct.
- + Le contrat public ne change pas : la page et CloudFront basculent sans modification de logique (P8.6c).
- + Un corps invalide coûte une Lambda de 0,2 s, jamais une microVM.
- − Un saut de plus (Lambda) sur le chemin de chaque question ; démarrage à froid de ~0,3 s.
- − Deux politiques de ressource portent des noms réservés (`rag-<env>-runtime`, `rag-<env>-bff`) : renommer un rôle exige de les mettre à jour.
- − Le rôle `rag-<env>-bff` n'est pas géré par la CI (qui ne gère que `rag-*-api`) ; à revoir avec la bascule (P8.6c) et le coupe-circuit (P8.11).
