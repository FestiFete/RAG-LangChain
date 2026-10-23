# ADR-0083 — La façade publique sur AgentCore : /api/* sert le BFF

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0082, ADR-0049, ADR-0051) | 2026-10-23 | Migration AgentCore (P8.6c) |

## Contexte

Le BFF (ADR-0082) publie un contrat de même forme que l'ancienne Lambda d'agent (`api`). La bascule prévue consistait à faire lire ce contrat par la couche `edge`, l'ancienne Lambda restant en place comme filet de secours. Constaté au moment de basculer : en dev, les couches `app` (ancienne Lambda), `edge` et `observability` **n'existaient plus** (environnement descendu avant la migration) ; en prod, aucune couche n'est déployée. La bascule devient donc le **premier déploiement** de la façade publique sur la nouvelle chaîne.

## Décision

- **`api_component`** (couches `edge` et `observability`) : le contrat lu pour `/api/*` et pour la surveillance, `api` (défaut) ou `bff`. Dev : `bff`. Revenir en arrière = remettre `api` (et redéployer la couche `app`).
- **La page** envoie un identifiant de session par onglet (`x-session-id`, `crypto.randomUUID()` dans `sessionStorage`) : aléatoire, rien sur le visiteur ; le Runtime y attache sa microVM, et y attachera la mémoire (P8.7). CloudFront le transmet déjà (politique d'origine « tous les en-têtes sauf Host »).
- **Le BFF journalise les mêmes événements que l'ancienne Lambda** (`answered`, `bad_request`, `upstream_unavailable`, `internal_error`) : les filtres et alarmes de `observability` fonctionnent sans changement. Les mesures propres à l'agent (refus, tokens) sont dans les journaux du Runtime : à reprendre en P8.8.
- **Déploiement en dev**, accepté explicitement : `edge` (CloudFront, WAF, forfait gratuit résiliable immédiatement, page) et `observability` (alarmes, tableau de bord, abonnement SNS), créés directement devant le BFF.

## Constaté

| Essai | Résultat |
|---|---|
| `apply` `edge` | 20 ressources ; distribution en 2 min 44 s : `https://d7sxq7nxag3pa.cloudfront.net` |
| `apply` `observability` | alarmes sur `rag-dev-bff` ; abonnement SNS en attente de confirmation |
| `GET /` | 200 (la page) |
| `GET /api/health` | 200 `{"status": "ok"}` (le BFF) |
| `POST /api/ask` (Bedrock suspendu), session fixée | **503**, `Retry-After: 3600`, « Le service est en pause » ; 1,8 s puis 0,7 s pour la même session |
| Journaux du BFF | `upstream_unavailable` (`reason: agent`), compté par le filtre `UpstreamUnavailable` |
| Même session, deux questions par le BFF | 4,4 s puis 0,8 s : la microVM du Runtime reste chaude pour la session |

## Options écartées

| Option | Raison |
|---|---|
| Recréer l'ancienne Lambda pour basculer « à chaud » | Elle n'existait plus ; la recréer pour la retirer aussitôt n'apporte rien, Bedrock étant suspendu pour les deux |
| Attendre la levée de la suspension de Bedrock | La chaîne publique (WAF, OAC, BFF, Runtime, Gateway) se vérifie dès maintenant ; le site répond honnêtement « en pause » |
| Laisser `observability` sur l'ancienne Lambda | Alarmes muettes, faute de trafic |

## Conséquences

- + La page publique de dev sert l'agent sur AgentCore : CloudFront → WAF → OAC → BFF → Runtime → Gateway → Cedar → outils.
- + Les alarmes existantes surveillent le chemin réel, sans réécriture.
- − Tant que la couche `app` existe dans le code, la CI `deploy-dev` (si `DEV_DEPLOY_ENABLED` repasse à `true`) recréerait l'ancienne Lambda, inutile : garder l'interrupteur coupé jusqu'à son retrait.
- − Le tableau de bord ne montre plus refus ni tokens (P8.8).
- − La prod n'a encore aucune couche ; la migration de la prod est l'objet de P8.14.
