# Inventaire partagé (context pack) — RAG-LangChain, 2026-10-23

Mode : **statique** (pas d'appel AWS en direct par les auditeurs). Commit audité : `3bddbf1d603f` (branche develop, après fusion de P8.10). Audit précédent : `docs/audit/2026-10-21/` (score global 77/100, maturité 4), constats listés dans `contexte/constats-2026-10-21.md`.

## Projet et contexte à respecter
- Démo publique pédagogique : RAG sur la Constitution française de 1958, un seul compte AWS (eu-west-3), budget de l'ordre de 20 $/mois.
- **Migration en cours vers Amazon Bedrock AgentCore** (phase P8, `docs/roadmap-agentcore.md`, ADR-0070 à ADR-0087). Faits : P8.1 à P8.10. Restent P8.11 FinOps, P8.12 et P8.13 (ateliers), P8.14 (prod et retrait).
- **Bedrock est suspendu sur le compte** : l'agent déployé répond 503 « en pause ». Les vérifications de bout en bout avec un modèle sont reportées (marquées 🔒).
- **Dev seul déployé** ; prod n'a aucune couche pendant la migration (P8.14 la reconstruira).
- **Prévu à P8.14, à ne pas compter comme un oubli** : retrait de l'ancienne Lambda d'agent (couche `app`, module `rag-api`, image `rag-api`, CI `deploy-dev`/`deploy-prod` à réécrire, `lambda-release.sh`) et de LangFuse (groupe uv `langfuse`, `tracing.py`, clés SSM). `DEV_DEPLOY_ENABLED=false` d'ici là (ADR-0073).
- **Reporté par décision** : test d'intrusion (AWS Security Agent) au retour de Bedrock (ADR-0087).

## Architecture cible en place (dev)
```
navigateur ─► CloudFront (+ WAF, OAC) ─┬─► S3 (page statique web/)
                                       └─► /api/* ─► BFF (Lambda zip, Function URL AWS_IAM, alias live)
                                                     └─► AgentCore Runtime (conteneur ARM64, endpoint « live », session = x-session-id)
                                                          ├─► Bedrock (profil eu.)                    [suspendu]
                                                          ├─► AgentCore Memory (événements 7 j, relecture 1 h)
                                                          └─► AgentCore Gateway (MCP, SigV4, politique Cedar ENFORCE)
                                                               └─► Lambda d'outils (search_constitution, get_article) ─► S3 Vectors (+ Bedrock embeddings)
```
- Identité : chaîne SigV4 ; le Runtime n'accepte que le rôle du BFF, la Gateway que le rôle du Runtime (et le testeur en dev) : politiques de ressource `Deny` sauf `aws:PrincipalArn` (ADR-0075, ADR-0082). Cedar : liste de 108 articles autorisés (ADR-0076).
- Réponses du Runtime : toujours HTTP 200 avec le vrai statut dans une enveloppe (ADR-0081) ; le BFF retraduit.
- Observabilité : ADOT dans l'image, Transaction Search (couche account), BFF en traçage actif, contenu des traces visible en dev, masqué hors dev (`AWS_REDACT_SPAN_ATTRIBUTES`), métriques de refus et de tokens lues dans les journaux du Runtime (ADR-0085).
- Évaluations : `scripts/evaluate_agentcore.py` (juges AgentCore, ADR-0086), pas encore en CI.
- Sécurité : limite de permissions qui réserve Bedrock aux rôles `api`, `runtime`, `tools` ; CI étendue aux rôles AgentCore ; rôle de plan sans accès aux conversations ; piste CloudTrail `rag-account` (données AgentCore hors chemin normal) ; `scripts/simulate_iam.py` (28 contrôles) (ADR-0087).

## Terraform
- Terraform 1.16.x, provider hashicorp/aws ~> 6.69 (verrous 6.69.1, 3 plateformes), backend S3 `rag-tfstate-069295248429-eu-west-3`, `use_lockfile`, une clé d'état par couche.
- Contrats inter-couches par SSM Parameter Store (`/rag/<env>/<couche>/<clé>`, ADR-0027), modules `contract-publish` / `contract-read` ; pas de `terraform_remote_state`.
- Modèle « module de couche » (ADR-0063) : `infra/layers/<couche>/` porte la logique, `infra/envs/<env>/<couche>/` ne porte que l'identité (backend, environnement, fournisseurs, tfvars). Contrôle `scripts/check_layer_identity.py` (pre-commit).

### Racines
| racine | rôle |
|---|---|
| `infra/bootstrap` | bucket d'état |
| `infra/account` | budget + coupe-circuit (rôles des contrats existants), Transaction Search, piste CloudTrail (appliquée par l'administrateur) |
| `infra/shared` | registres ECR (`rag-api`, `rag-agent`), OIDC GitHub (rôles plan/deploy), limite de permissions |
| `infra/envs/dev/{data,app,tools,gateway,agent,bff,edge,observability}` | couches de dev (ordre : data → app → tools → gateway → agent → bff → edge → observability) |
| `infra/envs/prod/{data,app,edge,observability}` | prod (aucune ressource déployée pendant la migration) |

### Modules (`infra/modules/`)
| module | ressources | variables | sorties |
|---|---|---|---|
| agent-runtime | 7 | 17 | 7 |
| agentcore-gateway | 7 | 10 | 8 |
| bff | 6 | 12 | 6 |
| budget-guard | 5 | 6 | 3 |
| container-registry | 3 | 5 | 4 |
| contract-publish | 1 | 5 | 2 |
| contract-read | 0 | 4 | 1 |
| frontend | 11 | 9 | 4 |
| github-oidc | 10 | 13 | 4 |
| observability | 12 | 13 | 4 |
| rag-api | 6 | 14 | 8 |
| rag-tools | 4 | 13 | 5 |
| vector-store | 2 | 6 | 5 |
| web-acl | 1 | 3 | 3 |

## Application (`src/`)
- `rag_app/` : config (pydantic-settings, `RAG_*`), providers (ollama|bedrock), store, agent (LangGraph, premier outil imposé), gateway (client MCP SigV4 maison), handler (cœur partagé Lambda/Runtime : `answer`), runtime (SDK bedrock-agentcore, enveloppe, mémoire, action `forget`), memory (AgentCore Memory), errors, tracing (LangFuse, ancienne Lambda), ingest, chunking.
- `rag_tools/` : Lambda d'outils (cible de la Gateway), `tool_schemas.json`.
- `rag_bff/` : BFF (bibliothèque standard + boto3 du runtime Lambda).
- Tests : `tests/` (pytest) : 136 réussis, 1 ignoré (module LangFuse, rejoué en CI dans son groupe).
- Dépendances : `pyproject.toml` + `uv.lock` ; groupes `local`, `lab`, `dev`, `runtime` (SDK AgentCore, ADOT 0.21), `langfuse` (incompatible avec `runtime`, `[tool.uv] conflicts`).
- Images : `Dockerfile` (ancienne Lambda), `Dockerfile.runtime` (Runtime : python:3.13-slim par empreinte, uid 10001, `opentelemetry-instrument`).
- `web/` : index.html (CSP en meta), app.js (session par onglet, `x-session-id`, « Nouvelle conversation »), style.css.

## CI/CD et outillage
- `.github/workflows/pull-request.yml` : pre-commit sur tout le dépôt, tests LangFuse dans leur groupe, matrice de 14 plans par OIDC (rôle `github-rag-ci-plan`).
- `.github/workflows/deploy-dev.yml` (désactivé par `DEV_DEPLOY_ENABLED=false`), `deploy-prod.yml` : ancienne Lambda, à réécrire en P8.14.
- `.pre-commit-config.yaml` : hooks fichiers, gitleaks, terraform fmt/validate/tflint/docs/checkov, actionlint, identité des couches, pytest, pip-audit (groupes `runtime` et `langfuse`, une CVE acceptée : ADR-0085).
- Scripts (`scripts/`) : apply-layer.sh, env.sh (cycle de vie d'un environnement), everything.sh (tout monter / tout démonter), push-image.sh, lambda-release.sh, invalidate-web.sh, call_bff.py, call_gateway.py, call_tool.py, invoke_runtime.py, generate_policy.py, list_articles.py, copy_vectors.py, check_layer_identity.py, evaluate_agentcore.py, simulate_iam.py, put_langfuse_keys.py. Racine : `evaluate.py`, `call_api.py` (garde-fou de qualité, ADR-0058).
- Couches `account`, `shared`, `tools`, `gateway`, `agent`, `bff` appliquées à la main par l'administrateur pendant la migration.

## Résultats des analyseurs (ce dossier)
- `tools.txt` : outils disponibles.
- `checkov-summary.txt` : 527 contrôles réussis, 0 échec, 108 exceptions (chacune avec sa justification).
- `tflint.txt` : vide (aucun constat).
- `pip-audit-prod.txt` : groupe `runtime` : CVE-2026-114603 (opentelemetry-api 1.44.0, acceptée, ADR-0085) ; groupe `langfuse` : rien.

## Documentation
- `docs/adr/` : 87 ADR (index `docs/adr/README.md`) ; migration AgentCore : ADR-0070 à ADR-0087.
- `docs/roadmap-agentcore.md`, `docs/architecture/`, `APPRENTISSAGE.md` (journal pédagogique, §1 à §76).

## Secrets (noms seulement)
- `/rag/shared/alert-email` (SSM), `/rag/<env>/langfuse/*` (SecureString, ancienne Lambda). Aucun secret pour AgentCore (identités IAM seulement).
