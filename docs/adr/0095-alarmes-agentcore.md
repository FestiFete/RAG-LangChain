# ADR-0095 — Alarmes AgentCore : Runtime, Gateway, mémoire, Cedar

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0053, ADR-0085) | 2026-11-30 | Reconstruction (C1c) |

## Contexte

Les alarmes de la couche `observability` (ADR-0053) datent de l'ancienne Lambda. Elles surveillent la fonction publique (aujourd'hui le BFF) et les événements de ses journaux (500, 503, tokens, coût estimé). Derrière le BFF, rien ne surveillait les services d'AgentCore : le Runtime (une microVM facturée par session), la Gateway, la mémoire de conversation et le moteur de politiques Cedar (décision Q13).

AgentCore publie gratuitement ses métriques dans l'espace `AWS/Bedrock-AgentCore` (constaté le 2026-11-30 ; la page de doc citée écrit `Bedrock-AgentCore`, sans le préfixe). Au moment de la décision, sur 12 heures : aucune erreur système ni limitation, 1 refus Cedar (un test) pour 65 autorisations, au plus 30 sessions par heure (pendant les évaluations).

## Décision

Cinq alarmes, créées seulement si l'environnement a un agent (variable `agentcore` du module), vers le sujet SNS des alertes de l'environnement :

| Alarme | Signal | Seuil |
|---|---|---|
| `<env>-agentcore-system-errors` | `SystemErrors` du Runtime + de la Gateway | > 0 sur 5 min |
| `<env>-agentcore-throttles` | `Throttles` du Runtime + de la Gateway | > 0 sur 5 min |
| `<env>-memory-system-errors` | `SystemErrors` de la mémoire (requête Metrics Insights sur `Resource`) | > 0 sur 5 min |
| `<env>-cedar-deny` | `DenyDecisions` du moteur Cedar | > 0 sur 5 min |
| `<env>-agentcore-sessions-high` | `Sessions` du Runtime | > 100 par heure |

- **Une alarme par signal**, qui additionne les séries concernées par un calcul de métriques (`FILL(…, 0)` : une série sans donnée compte zéro). On a moins d'alarmes facturées, et un seul e-mail par problème.
- **Dimensions vérifiées** contre les séries existantes : une dimension fausse donne une alarme qui ne se déclenche jamais, sans erreur.
- **La mémoire à part** : AWS ne publie ses séries d'erreurs qu'à la première erreur, et la documentation n'en donne pas les dimensions. Une requête Metrics Insights filtre sur `Resource` seulement ; elle n'accepte ni `OR` ni `IN`, d'où une alarme distincte. Les limitations de la mémoire remontent déjà en 503 par l'agent (alarme `upstream_unavailable`).
- **Un refus Cedar est une alarme** : en temps normal, l'agent n'appelle que ce que la politique permet. Un refus signale une injection de prompt réussie, ou un test.
- **Les sessions** : chaque session réveille une microVM (vCPU, et mémoire facturée pendant 300 s d'inactivité). Leur nombre signale une dérive de la dépense du Runtime bien avant le budget, dont la facturation arrive avec environ 24 h de retard.
- **Les tokens** restent couverts par l'alarme `bedrock-cost-daily` (ADR-0053), qui lit les journaux de l'agent. Les profils d'application (ADR-0094) ne la changent pas.

## Options écartées

| Option | Raison |
|---|---|
| Une alarme par série (Runtime, Gateway, chaque opération de la mémoire) | Une dizaine d'alarmes facturées et autant d'e-mails pour un même incident |
| Tout en Metrics Insights | `OR` et `IN` refusés : une requête par ressource. Les dimensions explicites sont vérifiables dès aujourd'hui |
| Mémoire par opération (`CreateEvent`, `ListEvents`, `DeleteEvent`) avec des dimensions supposées | Invérifiable tant qu'aucune erreur n'a été publiée : risque d'alarme muette |
| Seuil de sessions bas (30 par heure) | Les évaluations (14 + 14 questions) le franchiraient à chaque déploiement |

## Conséquences

- + Une panne ou une limitation d'AgentCore, une tentative d'outil interdit, ou une dérive du nombre de sessions déclenchent un e-mail en 5 minutes (une heure pour les sessions)
- + Coût : quelques dizaines de centimes par mois et par environnement
- - Les tests de refus Cedar (C2, jeu adversarial) déclencheront l'alarme `cedar-deny` : c'est attendu
- - L'alarme de la mémoire n'est vérifiable qu'à la première erreur réelle

## Références

- ADR-0053 (alarmes), ADR-0076 (Cedar), ADR-0085 (observabilité AgentCore), ADR-0093 et ADR-0094 (coûts)
- `infra/modules/observability/main.tf`, `infra/layers/observability/main.tf`
