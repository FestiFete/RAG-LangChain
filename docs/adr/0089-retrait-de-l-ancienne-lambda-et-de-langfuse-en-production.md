# ADR-0089 — Retrait de l'ancienne Lambda d'agent et de LangFuse en production

| Statut | Date | Phase |
|---|---|---|
| Accepté (remplace ADR-0024 pour l'agent, ADR-0055 ; précise ADR-0070, ADR-0085 ; ADR-0058, ADR-0065 et ADR-0067 suspendus jusqu'à C3) | 2026-11-30 | Reconstruction (A2) |

## Contexte

La migration vers AgentCore (P8) avait gardé l'ancienne Lambda d'agent (`rag-<env>-api`, couche `app`) et LangFuse, en prévoyant de les retirer à P8.14. Le 2026-11-30, avant de tout remonter (plan de reconstruction, phases A à E), ils étaient encore sur le chemin critique :

- `env.sh up` exigeait l'image de la Lambda, alors que la page passe par le BFF ;
- les workflows `deploy-dev` et `deploy-prod` ne savaient déployer et évaluer que la Lambda ;
- le cœur `answer`, partagé avec le Runtime, vivait dans l'adaptateur Lambda (constat d'audit MOD-F12) ;
- LangFuse imposait un groupe uv à part, en conflit avec ADOT (ADR-0085).

## Décision

| Sujet | Décision |
|---|---|
| Cœur du service | `rag_app/service.py` : valider, appeler l'agent, classer les erreurs (400, 503, 500), journaux sans contenu. Utilisé par le Runtime, `serve_web.py` et `evaluate.py` |
| Ancienne Lambda | Supprimés : `rag_app/handler.py`, `Dockerfile`, couches `app` (dev, prod), module `rag-api`, dépôt ECR `rag-api` et son contrat, `scripts/lambda-release.sh`. Le composant `api` sort du coupe-circuit et de la limite de permissions ; `/api/*` sert toujours le BFF (plus d'interrupteur `api_component`) |
| LangFuse | Retiré de la production : `rag_app/tracing.py`, réglages `RAG_LANGFUSE_*`, droit `ssm:GetParameter` sur `/rag/*/langfuse/*`, `scripts/put_langfuse_keys.py`. Il reste dans le groupe `lab` pour le laboratoire (V4). Depuis ADOT 0.24, les deux partagent OpenTelemetry 1.45 : plus de conflit de groupes |
| Clés LangFuse | Les 4 paramètres SSM `/rag/{dev,prod}/langfuse/*` sont supprimés. **Les clés ne sont pas renouvelées** (décision du 2026-11-30) : ce sont celles du laboratoire (`.env`) |
| Évaluation du service déployé | `evaluate.py deployed` (ex-`lambda`) et `call_api.py` visent le BFF ; l'appel direct d'une version Lambda disparaît |
| Workflows de déploiement | `deploy-dev.yml` et `deploy-prod.yml` sont **supprimés**, plutôt que laissés cassés : ils seront recréés pour AgentCore en C3 (endpoint candidat évalué avant bascule). D'ici là, dev se déploie par les scripts, comme pendant P8 |

## Options écartées

| Option | Raison |
|---|---|
| Garder la Lambda jusqu'à P8.14, comme prévu | Elle bloquait la reconstruction (`env.sh up`, CI) et aurait été recréée pour rien |
| Garder les workflows de déploiement tels quels | Ils référencent des fichiers supprimés : un workflow manuel lancé par erreur échouerait au milieu |
| Renouveler les clés LangFuse | Demandé de ne pas le faire maintenant ; le bucket d'état qui les a contenues en clair (TF-F10) a été détruit le 2026-10-26 |

## Conséquences

- + Un seul chemin servi (CloudFront → BFF → Runtime → Gateway → outils), un seul système de traces (AgentCore Observability), une seule image, un seul `pip-audit`.
- + Le cœur du service ne dépend plus d'aucun hôte : il se teste seul (`tests/test_service.py`).
- - **Risque accepté** : les clés LangFuse du laboratoire ont figuré en clair dans d'anciennes versions d'un état Terraform (TF-F10). Ce stockage n'existe plus, mais toute copie qui en aurait été faite resterait valable jusqu'au renouvellement.
- - Pas de déploiement automatique entre A2 et C3.

## Références

- ADR-0024, ADR-0055, ADR-0058, ADR-0065, ADR-0067, ADR-0070, ADR-0085 ; constats MOD-F12, TF-F10 (`docs/audit/2026-10-23/`)
