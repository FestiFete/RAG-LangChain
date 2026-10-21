# Inventaire partagé (context pack) — RAG-LangChain

Mode : **statique** (pas d'appel AWS en direct). Commit audité : `69d8a094a348` (branche develop).

## Projet
- Démo publique RAG (Constitution française de 1958) : agent LangGraph à outils, Bedrock (Claude Haiku 4.5 `eu.` + Cohere Embed v4 `eu.`), S3 Vectors, Lambda conteneur ARM64 derrière Function URL (AWS_IAM) + CloudFront OAC, page statique S3 privée, WAF (forfait CloudFront Free), budget < 20-30 €/mois, eu-west-3.
- Un compte AWS (069295248429), environnement **dev seul déployé** ; prod prévue avec les mêmes modules (ADR-0028).
- Racine : scripts du laboratoire d'apprentissage (V1-V4 : *.py à la racine, chroma_db/, data/) HORS périmètre de production ; production = `src/rag_app/` + `infra/` + `Dockerfile` + `.github/` + `scripts/` + `web/`.

## Terraform
- Terraform 1.16.6, provider hashicorp/aws ~> 6.69 (verrous 6.69.1, 3 plateformes), backend S3 `rag-tfstate-069295248429-eu-west-3`, `use_lockfile`, une clé d'état par couche.
- Contrats inter-couches par SSM Parameter Store (`/rag/<env>/<couche>/<clé>`, ADR-0027), pas de `terraform_remote_state`.

### Couches (racines)
| couche | clé d'état | modules appelés |
|---|---|---|
| `infra/bootstrap` | `bootstrap/terraform.tfstate` | — |
| `infra/shared` | `shared/terraform.tfstate` | container-registry, github-oidc |
| `infra/envs/dev/app` | `dev/app/terraform.tfstate` | rag-api |
| `infra/envs/dev/data` | `dev/data/terraform.tfstate` | vector-store |
| `infra/envs/dev/edge` | `dev/edge/terraform.tfstate` | frontend, web-acl |
| `infra/envs/dev/observability` | `dev/observability/terraform.tfstate` | budget-guard, observability |

### Modules
| module | ressources | variables | sorties |
|---|---|---|---|
| `infra/modules/budget-guard` | 5 | 6 | 3 |
| `infra/modules/container-registry` | 3 | 5 | 4 |
| `infra/modules/frontend` | 11 | 8 | 4 |
| `infra/modules/github-oidc` | 8 | 7 | 3 |
| `infra/modules/observability` | 11 | 12 | 4 |
| `infra/modules/rag-api` | 5 | 12 | 6 |
| `infra/modules/vector-store` | 2 | 6 | 5 |
| `infra/modules/web-acl` | 1 | 3 | 3 |

## Application
- `src/rag_app/` : config (pydantic-settings, variables RAG_*), providers (ollama|bedrock), store (S3 Vectors / Chroma), agent (LangGraph), handler (Function URL 2.0 : POST /api/ask, GET /api/health), tracing (LangFuse masqué), ingest. Tests : `tests/` (pytest, 50 tests).
- Dépendances : `pyproject.toml` + `uv.lock` (groupes local/lab/dev ; prod = langchain-aws, langchain-core, langgraph, pydantic-settings, langfuse).
- `Dockerfile` 2 étapes, bases figées par empreinte (public.ecr.aws/lambda/python:3.13, ghcr.io/astral-sh/uv:0.13.4), ARM64 ; `.dockerignore` liste blanche.
- `web/` : index.html (CSP en <meta>), app.js, style.css.

## CI/CD et outillage
- `.github/workflows/pull-request.yml` : pre-commit --all-files + matrice de plans (5 couches) par OIDC rôle lecture seule `github-rag-ci-plan`, commentaires de PR.
- `.github/workflows/deploy-dev.yml` : push develop → image ARM (GitOps image_tag) → apply data/app/edge (scripts/apply-layer.sh) → evaluate.py lambda --gate.
- `.github/dependabot.yml` : actions, docker, uv, terraform, pre-commit.
- `.pre-commit-config.yaml` : hooks fichiers, gitleaks, terraform fmt/validate/tflint/docs/checkov, actionlint, pytest, pip-audit.
- Scripts : `scripts/{apply-layer.sh,push-image.sh,invalidate-web.sh,put_langfuse_keys.py}` ; `call_api.py`, `evaluate.py` (racine, utilisés en prod/CI).
- Branche par défaut develop ; main = prod (pas encore utilisée).

## Secrets (noms seulement)
- SSM SecureString `/rag/dev/langfuse/public-key`, `/rag/dev/langfuse/secret-key` (hors Terraform) ; SSM `/rag/shared/alert-email` (String, hors Terraform). Aucun secret dans le dépôt (gitleaks). `.env` local ignoré par git.

## Documentation
- `docs/adr/` : 59 ADR (0021-0059 = production) ; `docs/roadmap-production.md` ; `docs/architecture/` (dont 07-production-aws.md) ; `APPRENTISSAGE.md` (journal pédagogique, §1-§49) ; README par module (terraform-docs).

## Faits d'exploitation connus (documentés)
- Bedrock suspendu sur le compte depuis 2026-10-19 (Error 002) : l'API renvoie 500 ; garde-fou CI rouge (attendu).
- Coupe-circuit budgétaire testé de bout en bout le 2026-10-21 ; budget 20 USD.
- Réservation d'exécutions Lambda dev = 1.

## Scans (dans scans/)
- checkov 3.3.20 (PyPI) : terraform 251 réussis / 0 échec / 49 exceptions motivées (`checkov-skipped.txt`) ; dockerfile 43/0/2 ; github_actions 156/0/0.
- tflint 0.64 + ruleset aws 0.49 : 0 avertissement sur 14 répertoires. terraform fmt : propre.
- pip-audit : production 0 vulnérabilité ; tous groupes : chromadb 1.5.9 (5 avis, groupe local, hors image).
- actionlint, shellcheck (scripts/) : propres. pytest : 50 réussis.
- Absents : trivy, tfsec (non installés, non requis).
