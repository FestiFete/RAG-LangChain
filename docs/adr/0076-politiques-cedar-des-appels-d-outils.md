# ADR-0076 — Des politiques Cedar pour chaque appel d'outil (AgentCore Policy)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0074, ADR-0075) | 2026-10-23 | Migration AgentCore (P8.4) |

## Contexte

Depuis P8.3 (ADR-0075), seuls le rôle du Runtime et, en dev, le rôle testeur peuvent parler à la Gateway. Mais une fois entrés, ils peuvent appeler n'importe quel outil avec n'importe quels arguments : seule la Lambda les valide, **après** l'appel. ADR-0070 prévoit un moteur de politiques qui décide de chaque appel d'outil, **avant** la Lambda : seulement nos 2 outils, et `get_article` avec un numéro valide.

AgentCore Policy évalue des politiques **Cedar** : refus par défaut, un `forbid` l'emporte toujours, et `tools/list` ne montre que les outils qu'un appelant pourrait appeler. Cedar n'a **pas d'expressions régulières** : seulement `==`, `like` (joker `*`) et l'appartenance à un ensemble.

## Décision

- **Un moteur de politiques par Gateway** (`rag_<env>_gateway`), rattaché à la Gateway en `ENFORCE` (variable `policy_engine_mode`, `LOG_ONLY` pour un essai). Le rôle de la Gateway reçoit `GetPolicyEngine` (sur le moteur), `AuthorizeAction` et `PartiallyAuthorizeActions` (sur le moteur et la Gateway, désignée par motif) ; la limite de permissions de `shared` gagne `AuthorizeWithProjectPolicyEngines`.
- **Une politique `permit` par outil**, écrite en Cedar lisible dans `infra/layers/gateway/policies/*.cedar.tftpl`, complétée par Terraform (ARN de la Gateway, appelants, articles) :
  - les deux exigent un appelant prévu : `principal is AgentCore::IamEntity` et son `id` (l'ARN STS du rôle endossé, sans nom de session) parmi `rag-<env>-runtime` et le testeur ;
  - `get_article` exige en plus `context.input.number` parmi les **108 articles** de l'index.
- **La liste des articles** (`policies/articles.json`) est tirée des clés de l'index par `scripts/list_articles.py`, sans Bedrock ; un test vérifie que chaque numéro est accepté par la Lambda et que `78` (abrogé) ou `49-3` (un alinéa) n'y sont pas.
- **Validation `FAIL_ON_ANY_FINDINGS`** (par défaut) : l'analyse automatique refuse une politique invalide, trop large ou sans effet. Les deux sont passées.
- **`scripts/call_gateway.py`** distingue le refus Cedar (🛡️) d'un refus IAM (🚫 HTTP 403) et d'une erreur de l'outil (❌).

## Constaté

| Mode | Appel (`--as tester`) | Réponse |
|---|---|---|
| `LOG_ONLY` | `get_article "1er"` | ✅ l'article 1 ; métrique `DenyDecisions` (Mode=LOG_ONLY) = 1 : Cedar **aurait** refusé |
| `ENFORCE` | `tools/list` | les 2 outils (chacun est autorisable pour le testeur) |
| `ENFORCE` | `get_article "49"` | ✅ ; `AllowDecisions` (Mode=ENFORCE) |
| `ENFORCE` | `get_article "1er"`, `"49-3"` | 🛡️ **HTTP 200**, JSON-RPC `-32002` « Tool Execution Denied: Tool call not allowed due to policy enforcement [No policy applies to the request (denied by default).] » |
| `ENFORCE` | administrateur en direct | 🚫 **HTTP 403**, JSON-RPC `-32002` « Authorization error » (P8.3, inchangé) |

- Le refus Cedar est une **erreur JSON-RPC** dans une réponse HTTP 200, et non un résultat `isError: true` comme l'annonce la documentation. Même code `-32002` que le refus IAM : c'est le **code HTTP** qui dit qui a refusé.
- Les métriques `AWS/Bedrock-AgentCore` (`AllowDecisions`, `DenyDecisions`, `NoDeterminingPolicies`, par mode, moteur, politique, outil) sont publiées sans configuration.
- La création des politiques **n'a pas** été bloquée par la politique de ressource de P8.3, bien qu'AgentCore valide une politique contre la Gateway.
- Premier rattachement refusé : « Access denied while calling GetPolicyEngine … with Gateway role ». Le droit venait d'être ajouté au rôle, une seconde plus tôt : cohérence différée d'IAM, comme en P8.2. La Gateway attend désormais, elle aussi, le `time_sleep` qui suit chaque changement du rôle.

## Options écartées

| Option | Raison |
|---|---|
| Contraindre `number` par `like` (liste noire de motifs) | Incomplète par nature : on n'énumère pas tout ce qui est faux |
| Schéma en entiers (`article`, `sous_article`) et comparaisons | Change le contrat de l'outil ; `1 ≤ article ≤ 89` laisse passer 78 à 86, abrogés |
| Une seule politique pour les deux outils (`action in [...]`) | Une condition sur `context.input` n'a de sens que pour un outil précis |
| Politiques écrites dans Terraform (heredoc) | Le Cedar se lit mieux dans son propre fichier, revu comme du code |
| `IGNORE_ALL_FINDINGS` | Rien ne le justifie : nos politiques passent l'analyse automatique |
| Rattachement directement en `ENFORCE` | En prod, on essaie d'abord en `LOG_ONLY` et on lit `DenyDecisions` ; fait ici à la main (`-var`) |

## Conséquences

- + Deux contrôles indépendants avant la Lambda : **qui** (IAM, P8.3) et **quoi** (Cedar). Un appel hors liste ne coûte ni Lambda ni lecture S3 Vectors.
- + Le refus par défaut protège aussi l'avenir : un outil ajouté à la cible est refusé tant qu'aucune politique ne l'autorise.
- + Coût : 0,000025 $ par décision (`tools/call` et `tools/list`) ; aucun coût au repos.
- − `1er`, `49.3` ou `49-3`, que la Lambda savait lire, sont désormais refusés : la description de `number` devra le dire au LLM (P8.5), et l'agent réessaiera avec `1` ou `49`. **Fait** : ADR-0078 (constaté : `49-3` refusé, puis `49`).
- − La liste des articles est une copie de l'index : après une ré-indexation qui ajoute ou retire des articles, relancer `scripts/list_articles.py` puis appliquer la couche `gateway`.
- − Les appelants sont écrits deux fois (politique de ressource IAM et Cedar) : voulu (défense en profondeur), mais un nouveau rôle doit être ajouté aux deux.
- − La rédaction en langage naturel (`start-policy-generation`) et sa comparaison avec ces politiques restent à faire (P8.4, seconde brique). **Fait** : ADR-0077.
