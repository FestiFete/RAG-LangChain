# ADR-0090 — Cycle de vie compatible AgentCore, et quatre gains rapides de l'audit

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0068, ADR-0069, ADR-0085, ADR-0087) | 2026-11-30 | Reconstruction (A3) |

## Contexte

Le ré-audit du 2026-10-23 relevait que les scripts de cycle de vie n'avaient pas suivi AgentCore (REL-F10), et quatre défauts à corriger rapidement (PERF-F9, SEC-F13, SEC-F12, TF-F11). La reconstruction du 2026-11-30 passe par ces scripts : ils doivent être justes avant.

## Décision

| Constat | Décision |
|---|---|
| REL-F10, TF-F14 : `everything.sh` et `env.sh` ignoraient l'agent | `everything.sh up` reconstruit l'image de l'agent désignée par chaque `envs/<env>/agent` (depuis SON commit, `Dockerfile.runtime`) ; `down` supprime le dépôt `rag-agent` ; l'inventaire couvre AgentCore (Runtime, Gateway, mémoire, moteur Cedar), le WAF, la piste CloudTrail, l'OIDC et les journaux. `env.sh` vérifie l'image de l'agent, plus celle de la Lambda (ADR-0089) |
| TF-F11 : le coupe-circuit ne protège que les rôles présents à son dernier apply | `env.sh up` **réapplique la couche `account` en dernier** : tout rôle neuf est couvert dès son déploiement |
| PERF-F9 : `ToolNode` lance en parallèle les appels d'outils d'un tour, au-delà du plafond de la Lambda d'outils | `RAG_MAX_TOOL_CONCURRENCY` (2) passé au graphe (`max_concurrency`) ; règle écrite : plafond des outils = réservation du BFF × ce nombre |
| SEC-F13 : contenu des conversations gardé 14 jours dans les traces de dev, contre 7 promis | Journaux du Runtime : **7 jours quand le contenu est tracé** (dev), 14 sinon ; `aws/spans` (toutes les traces du compte, créé par X-Ray) réglé à 7 jours par `env.sh up` ; avis de la page complété (l'environnement de test garde le contenu dans ses traces) |
| SEC-F12 : la limite autorisait Bedrock à tout rôle `rag-*-runtime` ou `rag-*-tools`, et la CI pouvait réécrire une confiance | La limite et la CI ne connaissent plus que des **noms exacts** (`rag-<env>-runtime`, `rag-<env>-tools`, `-bff`, `-gateway`, `rag-dev-gateway-tester`) ; `iam:UpdateAssumeRolePolicy` retiré du rôle de déploiement ; deux contrôles de plus dans `scripts/simulate_iam.py` |

## Options écartées

| Option | Raison |
|---|---|
| Masquer le contenu en dev aussi (`trace_content = false`) | Les évaluations du service déployé jugent le contenu des traces (ADR-0086) ; décision du 2026-11-30 : garder le contenu en dev, 7 jours |
| Interdire les appels d'outils parallèles | Plus d'allers-retours avec le modèle (latence, tokens) pour les questions comparatives |
| Étiquette de rôle exigée par la limite (alternative de SEC-F12) | Un mécanisme de plus ; les noms exacts suffisent tant que les environnements sont deux |

## Conséquences

- + `everything.sh down` puis `up` reconstruisent l'architecture servie, et le coupe-circuit couvre tout rôle qui peut appeler Bedrock.
- - Ajouter un environnement impose de l'ajouter à `shared` (variable `environments`) **et** à `account`.
- - Changer la confiance d'un rôle géré par la CI demande désormais un apply administrateur.
- - La conservation de `aws/spans` n'existe qu'après la première trace : `env.sh up` la règle, ou le signale.

## Références

- `docs/audit/2026-10-23/` : REL-F10, TF-F11, TF-F14, PERF-F9, SEC-F12, SEC-F13 ; ADR-0068, ADR-0069, ADR-0085, ADR-0086, ADR-0087
