# ADR-0087 — Sécurité AgentCore : Bedrock réservé aux rôles protégés, CI étendue, conversations hors de portée

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0060, ADR-0054, ADR-0075 ; s'appuie sur ADR-0084, ADR-0085) | 2026-10-23 | Migration AgentCore (P8.10) |

## Contexte

Avec la migration (P8.1 à P8.9), le projet a cinq nouveaux rôles : `runtime`, `tools`, `gateway`, `gateway-tester` et `bff`. Ils sont appliqués à la main, puisque la CI ne gère que `rag-*-api`. Trois questions restaient ouvertes :

- **Bedrock** : la limite de permissions (ADR-0060) autorisait `bedrock:InvokeModel` à **tout** rôle du projet. Une politique trop large sur le BFF ou la Gateway aurait donc ouvert une dépense que le coupe-circuit ne voit pas : il ne protège que les rôles qui appellent Bedrock (ADR-0085).
- **Les conversations** : elles vivent désormais à plusieurs endroits.
  - les traces de dev, avec leur contenu (ADR-0085) ;
  - `aws/spans` ;
  - la mémoire, 7 jours (ADR-0084).
- **L'audit** : les appels à l'agent, aux outils et à la mémoire sont des événements de **données**. Ils sont absents de l'historique CloudTrail, et le compte n'avait aucune piste (question ouverte d'ADR-0075).

## Décision

**Limite de permissions** (`github-rag-ci-workload-boundary`) : `bedrock:InvokeModel` exige que `aws:PrincipalArn` soit l'un de `rag-*-api`, `rag-*-runtime` ou `rag-*-tools`. Ce sont exactement les rôles que protège le coupe-circuit (couche `account`, contrats `api`, `agent`, `tools`).

**CI** (rôle `github-rag-ci-deploy`) :
- elle gère aussi `rag-*-runtime`, `rag-*-tools`, `rag-*-bff`, `rag-*-gateway` et `rag-*-gateway-tester`, toujours sous la limite ;
- elle peut confier un rôle du projet à `bedrock-agentcore.amazonaws.com`, en plus de Lambda.

C'est un préalable à la réécriture de la CI (P8.14).

**Rôle de plan** (chaque pull request) : refus explicites de lire les conversations. Décrire les ressources reste permis, puisque c'est ce que lit `terraform plan`. Sont refusés :
- les journaux `/aws/bedrock-agentcore/*` (agent, évaluations) et `aws/spans*` (`GetLogEvents`, `FilterLogEvents`, `StartQuery`, `StartLiveTail`, `GetLogRecord`, `Unmask`) ;
- les événements de la mémoire (`ListEvents`, `GetEvent`, enregistrements) ;
- les traces X-Ray (`BatchGetTraces`, `GetTraceGraph`) ;
- les fichiers de la piste CloudTrail.

**Piste CloudTrail `rag-account`** (couche `account`), décision du 2026-10-23 :
- **événements de gestion** : toutes les régions, première copie gratuite ;
- **événements de données d'AgentCore** (Runtime, RuntimeEndpoint, Gateway, Memory), **sauf le chemin normal** : le BFF vers l'agent, l'agent vers ses outils et sa mémoire (`userIdentity.arn` *ne commence pas par* le rôle attendu) ;
- **stockage** : bucket S3 dédié, SSE-S3, sans ACL, HTTPS seulement, fichiers signés (validation), effacés à **90 jours**.

**Simulation** : `scripts/simulate_iam.py` interroge le simulateur d'IAM sur les politiques en place et attend un verdict pour chaque garde-fou (28 contrôles). Un seul écart donne le code de sortie 1.

**Test d'intrusion (AWS Security Agent)** : reporté au retour de Bedrock (décision du 2026-10-23). Les raisons :
- le volet IA (injection de prompt, fuite du prompt système) n'a rien à tester tant que `/api/ask` répond 503 ;
- un test coûte environ 1 200 $ hors essai gratuit, et l'éligibilité du compte à l'essai n'est pas vérifiée.

La procédure prévue :
1. vérifier l'essai (Billing → Free Tier) ;
2. créer l'Agent Space ;
3. vérifier le domaine par le fichier `/.well-known/aws/securityagent-domain-verification.json` déposé sur le site, puisqu'on ne peut pas poser d'enregistrement DNS sur `*.cloudfront.net` ;
4. poser une exception WAF temporaire, par en-tête secret transmis par le test, puisque la règle de débit bloque au-delà de 30 requêtes en 5 minutes ;
5. scope « application IA », 20 heures de tâche au plus, Function URL hors périmètre ;
6. une fois le test fini, retirer l'exception et supprimer l'Agent Space.

## Constaté

| Essai | Résultat |
|---|---|
| Simulation **avant** (limite et CI) | 12/18 : BFF, Gateway et testeur pourraient appeler Bedrock avec tous les droits ; la CI ne peut ni créer les rôles d'AgentCore ni les confier à AgentCore |
| Simulation après `apply` `shared` | 18/18 |
| Agent de dev après la nouvelle limite | 503 « en pause » avec `ValidationException` (suspension de Bedrock), pas `AccessDenied` : le Runtime garde son droit |
| Simulation du rôle de plan **avant** | une PR peut chercher dans les journaux de l'agent et dans `aws/spans`, lire la mémoire (`ListEvents`, `GetEvent`) et les traces X-Ray |
| Simulation complète après correction | **28/28** |
| Piste active, question normale par le BFF | `InvokeGateway` journalisé **avec le corps** de la requête JSON-RPC et le résultat de l'outil (liste des outils, arguments, texte de l'article) |
| Filtre sur `userIdentity.arn`, puis : une question par le BFF, un appel direct de l'administrateur au Runtime, un appel du testeur à la Gateway | dans la piste : `InvokeAgentRuntime` de l'administrateur (**AccessDenied**), 3 `InvokeGateway` du testeur ; **rien** du chemin normal (ni agent, ni outils, ni mémoire) |

## Options écartées

| Option | Raison |
|---|---|
| Couvrir le BFF et la Gateway par le coupe-circuit | Les ajouter à la liste ne les empêcherait pas d'appeler Bedrock ; la limite le leur interdit, et c'est vérifiable par le simulateur |
| Garder la CI limitée à `rag-*-api` | Les couches AgentCore resteraient appliquées à la main : la réécriture de la CI (P8.14) l'exige |
| Journaliser toutes les données d'AgentCore | Les corps des requêtes portent la question du visiteur et les extraits : 90 jours de conversations dans S3, hors de la promesse de la page (7 jours, effaçables) et hors de portée du bouton « Nouvelle conversation » |
| Piste complète (S3, Lambda…) | Volume et coût moins prévisibles ; décision du 2026-10-23 |
| Chiffrement KMS de la piste | ~1 $/mois pour une clé ; les fichiers sont signés |
| Exception WAF préparée dès maintenant | Sa valeur secrète serait lisible dans la configuration du WAF par le rôle de plan ; posée le jour du test, retirée après |

## Conséquences

- + Seuls trois motifs de rôles peuvent dépenser du Bedrock, tous protégés par le coupe-circuit ; c'est vérifié, pas seulement écrit.
- + La CI pourra déployer les couches AgentCore sans élargir ses droits au-delà de la limite.
- + Une pull request, même modifiée pour lire les journaux, ne voit pas les conversations.
- + Toute identité inattendue qui appelle l'agent, les outils ou la mémoire laisse une trace pendant 90 jours, acceptée ou refusée.
- − Le chemin normal n'est pas dans la piste : on s'appuie sur nos journaux (BFF, Runtime), qui tracent chaque appel par `request_id`.
- − `scripts/simulate_iam.py` doit suivre chaque nouveau garde-fou ; il n'est pas encore lancé par la CI.
- − Le test d'intrusion reste à faire, avec Bedrock.
