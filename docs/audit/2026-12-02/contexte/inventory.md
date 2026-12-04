# Inventaire partagé — audit du 2026-12-02

Cible : dépôt `RAG-LangChain`, worktree `docs/e3-documentation` = `develop` (commit `3e78d33d5f74`) + documentation E3. Mode : **statique + AWS en lecture seule** (profil `rag-dev`, eu-west-3 ; CloudFront et WAF en global/us-east-1). Audit précédent : `docs/audit/2026-10-23/` (76/100, maturité 4), avant la reconstruction.

## Ce qui a changé depuis l'audit du 2026-10-23

Reconstruction A → E (`docs/roadmap-reconstruction.md`, ADR-0089 à ADR-0101) :
- ancienne Lambda d'agent et LangFuse **retirés** de la prod (ADR-0089) ;
- **dev et prod en service** sur AgentCore (Runtime, Gateway + Cedar ENFORCE, Memory, Observability, Evaluations) depuis le 2026-12-01 ;
- coûts : coupe-circuit étendu au BFF et au filtre, étiquettes de coût, moniteur d'anomalies, profils d'inférence d'application, alarmes AgentCore (ADR-0093 à 0095) ; coupe-circuit **testé de bout en bout** (ADR-0100) ;
- sécurité IA : filtre Bedrock Guardrails `PROMPT_ATTACK` en **détection** dans le BFF, jeu adversarial déterministe (37 cas), red team promptfoo, prompt durci (ADR-0096) ;
- harness des agents de code : `CLAUDE.md`, hook de garde, ruff, mesure de la recherche (ADR-0097) ;
- CI : `deploy-dev` (candidat évalué avant la bascule de `live`), `deploy-prod` manuel (image identique à la dev, AgentCore Evaluations, contrôle, retour arrière) (ADR-0098, ADR-0099) ;
- recherche : extraits enrichis, reranker écarté (ADR-0101) ;
- documentation : `docs/architecture/10-agentcore-en-service.md`, `docs/exploitation.md`, `docs/roadmap-reconstruction.md`.

## Arborescence et volumes

| Partie | Rôle | Lignes |
|---|---|---|
| `src/rag_app/` | agent LangGraph servi par AgentCore Runtime (image `Dockerfile.runtime`) ; ingestion ; contextes | ≈ 1 830 (src entier) |
| `src/rag_tools/` | Lambda d'outils (zip, sans LangChain) derrière la Gateway | (inclus) |
| `src/rag_bff/` | BFF (zip) : seul appelant du Runtime ; filtre d'attaques | (inclus) |
| `web/` | page statique (HTML, JS, CSS) | ≈ 490 |
| `scripts/` | déploiement, appels, portes de qualité, copie des vecteurs, simulateur IAM | ≈ 1 510 (Python) + shell |
| `tests/` | pytest sans réseau | ≈ 1 560 ; 239 tests |
| `*.py` racine | laboratoire V1–V4 (local) | ≈ 2 200 |
| `infra/` | Terraform | ≈ 7 210 |
| `docs/` | architecture, exploitation, 101 ADR, audits | ≈ 10 000 lignes de Markdown |

## Terraform

- **Racines** : `infra/bootstrap`, `infra/account`, `infra/shared`, `infra/envs/dev/{data,tools,gateway,agent,bff,edge,observability}`, `infra/envs/prod/{data,tools,gateway,agent,bff,edge,observability}`. Une clé d'état S3 par couche (verrou natif `use_lockfile`). Contrats SSM `/rag/<env>/<couche>/*` (pas de `terraform_remote_state`). `scripts/check_layer_identity.py` : 17 couches conformes.
- **Modules de couche** (`infra/layers/`) : agent, bff, data, edge, gateway, observability, tools.
- **Modules** (`infra/modules/`) : agent-runtime, agentcore-gateway, bff, budget-guard, container-registry, contract-publish, contract-read, frontend, github-oidc, observability, prompt-guardrail, rag-tools, vector-store, web-acl.
- Fournisseur AWS ~> 6.69 (verrous : 6.74.0, trois plateformes). Terraform 1.16.6 en CI.
- 38 dossiers contenant du Terraform (`contexte/terraform-dirs.txt`).

## CI/CD (`.github/workflows/`)

- `pull-request.yml` : pre-commit sur tout le dépôt (fmt, validate, tflint, terraform-docs, checkov, gitleaks, actionlint, identité des couches, pytest, ruff, pip-audit), puis `terraform plan` de 16 couches (rôle de PLAN en lecture seule, par OIDC), plan commenté dans la PR.
- `deploy-dev.yml` : à chaque push sur `develop` (interrupteur `DEV_DEPLOY_ENABLED`) : image ARM64 → couches dev (`live` figé) → évaluation du candidat `DEFAULT` (référence + adversarial) → bascule.
- `deploy-prod.yml` : manuel sur `main`, environnement GitHub `prod`.
- Actions figées par SHA ; Dependabot (pip, actions, terraform).

## Analyses (dans `contexte/`)

| Outil | Résultat |
|---|---|
| checkov 3.3.20 (terraform) | 470 réussis, **0 échec**, 93 ignorés avec justification `checkov:skip` (`checkov-summary.txt`) |
| tflint 0.64.0 | **0 alerte** (`tflint.txt`) |
| pip-audit (image du Runtime) | **aucune vulnérabilité** (`pip-audit-prod.txt`) |
| ruff | aucune alerte (`ruff.txt`) |
| pytest | **239 réussis** (`pytest.txt`) |
| trivy, tfsec | absents (non installés) |

## AWS en lecture seule (`contexte/aws/`, 2026-12-02)

| Ressource | Constat |
|---|---|
| Lambda (`lambda.json`, `lambda-concurrence.txt`) | 4 : `rag-{dev,prod}-{bff,tools}` ; exécutions réservées dev-bff 1, dev-tools 2, prod-bff 2, prod-tools 4 |
| AgentCore (`agentcore-*.json`) | 2 Runtimes (`rag_dev_agent`, `rag_prod_agent`), 2 Gateways, 2 mémoires, tous actifs |
| Guardrails (`guardrails.json`) | 3 : dev CLASSIC et STANDARD, prod STANDARD (mode détection) |
| Profils d'application (`profils-application.json`) | 4 (llm et embedding, par environnement), étiquetés |
| Alarmes (`alarmes.json`) | 28 (14 par environnement), vers SNS `rag-<env>-alerts` |
| Journaux (`journaux.json`) | Runtime dev 7 j, prod 14 j ; Lambda 14 j ; `aws/spans` 7 j ; chiffrement par défaut (pas de KMS dédié) |
| S3 (`s3.txt`) | 4 buckets `rag-*` : SSE-S3 (AES256), blocage public complet ; versionnage seulement sur l'état Terraform |
| S3 Vectors (`s3vectors.json`) | 2 buckets (dev, prod) |
| CloudTrail (`cloudtrail.json`) | `rag-account` multirégion, validation des fichiers activée, sans KMS |
| CloudFront (`cloudfront.json`) | 2 distributions, `redirect-to-https`, WAF attaché ; certificat par défut `*.cloudfront.net` (TLS minimum reporté `TLSv1`) |
| WAF (`waf.json`) | 2 ACL web (CLOUDFRONT) |
| ECR (`ecr.json`) | `rag-agent` : analyse à l'envoi, étiquettes immuables, chiffrement KMS |
| Budgets (`budgets.json`) | `rag-account-monthly` 20 $, action APPLY_IAM_POLICY sur 6 rôles (dev + prod) |
| SSM (`ssm-parametres.json`) | 79 paramètres `/rag/*` (noms seulement) |
| IAM (`iam-roles.json`) | 12 rôles `rag-*` et `github-rag-ci-*`, limite de permissions sur les rôles de charge |
| Coûts (`couts-decembre.json`) | 1ᵉʳ décembre : **8,88 $** définitif (Haiku 3,74 ; AgentCore 3,10 ; TVA 1,81 ; reranker 0,19 ; Bedrock 0,19) : reconstruction, red team, évaluations. 2 décembre : 0,47 $. Le chiffre de 2,20 $ relevé le 1ᵉʳ à 18:00 était provisoire |

## Mesures de qualité en service (prod, 2026-12-02)

Référence 11/11, 14/14, 10/10 ; AgentCore Evaluations 100 % (4 critères) ; jeu adversarial 37/37 ; recherche (50 questions difficiles) Hit@4 49/50, MRR 0,94 ; simulateur IAM 36/36 ; coupe-circuit prouvé (503 « en pause »).

## Contexte à ne PAS compter comme un oubli

Démo pédagogique publique, compte unique, budget 20 $/mois, un seul mainteneur ; région eu-west-3 seule (pas de multirégion voulu, ADR-0030) ; filtre d'attaques volontairement en **détection** (faux positif mesuré, ADR-0096) ; second appelant du Runtime en dev seulement (ADR-0098) ; test d'intrusion hors périmètre (Q7).
