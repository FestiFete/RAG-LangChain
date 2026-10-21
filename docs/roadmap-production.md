# Feuille de route : mise en production sur AWS

Objectif (ADR-0021) : une **démo publique** de l'agent RAG, conforme au **AWS Well-Architected Framework**, pour **moins de 20 à 30 € par mois**. Architecture cible : [07-production-aws](architecture/07-production-aws.md).

Méthode : une brique à la fois, exécutée et observée, documentée dans `APPRENTISSAGE.md`, avec un commit par étape.

| Phase | Statut |
|---|---|
| P0. Prérequis | ✅ (Claude 5.5 en attente du formulaire Anthropic) — ⚠️ 2026-10-19 : Bedrock suspendu sur le compte (vérification AWS, ticket au support) |
| P1. Application prête pour la production | ✅ |
| P2. Socle Terraform et données | ✅ |
| P3. API | ✅ |
| P4. Façade web et sécurité | ✅ |
| P5. Exploitation | ✅ (coupe-circuit testé le 2026-10-21 ; traces complètes en attente du rétablissement de Bedrock) |
| P6. CI/CD | ✅ (garde-fou vert en attente du rétablissement de Bedrock ; P6.4 avec P7) |
| P7. Production et audit | À faire |

---

## P0 — Prérequis

**Livrables**
- Outils installés : AWS CLI v2, Terraform (versions figées).
- Connexion au compte AWS par **SSO** (identifiants temporaires).
- Vérifications dans le compte, région `eu-west-3` (ADR-0030) :
  - modèles Bedrock disponibles et accès accordés (Claude via profil d'inférence UE, Titan Text Embeddings V2, Cohere Embed Multilingual v3) ;
  - disponibilité de S3 Vectors ;
  - éligibilité au forfait gratuit CloudFront (ADR-0026).
- Dépôt lié à `FestiFete/RAG-LangChain`.

**Critère de fin** : `aws sts get-caller-identity` et `terraform version` fonctionnent ; un appel Bedrock de test répond depuis `eu-west-3`.

**Résultats (19 octobre 2026)**

| Vérification | Résultat |
|---|---|
| Outils | ✅ AWS CLI 2.38.1, Terraform 1.16.6 |
| Identité | ✅ IAM Identity Center activé (avec AWS Organizations), profil SSO `rag-dev`, rôle AdministratorAccess |
| Modèles Bedrock (`eu-west-3`) | ✅ Claude Haiku 5.5 et Sonnet 5.5 via profils `eu.` ; Titan Text Embeddings V2 et Cohere Embed Multilingual v3 en région ; Cohere Embed v4 via profil `eu.` |
| Appels Bedrock | ✅ après vérification du compte : Haiku 4.5, Sonnet 4.6, embeddings ; ❌ Claude 5.5 « not available for this account » (formulaire de cas d'usage Anthropic à soumettre) |
| S3 Vectors | ✅ accessible en `eu-west-3` |
| Offre du compte | ✅ `PAID` : éligible au forfait gratuit CloudFront |
| Lambda | ⚠️ 10 exécutions simultanées pour le compte : réservation impossible → **ticket au support pour revenir à 1000 (P3.1, ADR-0043)** |
| Dépôt | ✅ lié à `FestiFete/RAG-LangChain` (fusion du commit initial, tags poussés) |
| MCP AWS | ✅ serveur managé, lecture seule, point d'accès UE, configuré dans `.mcp.json` (ADR-0035) |

## P1 — Application prête pour la production

**Livrables**
- Restructuration en paquet `app/` : cœur RAG (chargement, découpage, recherche, agent), point d'entrée Lambda, ingestion.
- Configuration par **variables d'environnement** ; **abstraction du fournisseur** `ollama | bedrock` (ADR-0034).
- Ré-indexation avec les embeddings Bedrock ; choix Titan V2 ou Cohere **par la mesure** (`compare_chunking.py` adapté).
- Évaluation de l'agent sur Bedrock avec `experiment.py` : **comparaison avec qwen3:8b** (piste 2) ; confirmation d'ADR-0033.
- Limites applicatives : longueur de question, nombre d'appels d'outils, `max_tokens`.
- Tests unitaires (loader, routeur, refus, fusion d'outils).

**Critère de fin** : la même base de code tourne en local (Ollama) et sur Bedrock ; scores Bedrock ≥ scores qwen3:8b.

| Brique | Statut |
|---|---|
| P1.1 Paquet `src/rag_app`, configuration `RAG_*`, fournisseurs, tests | ✅ 19 tests ; `evaluate.py app` : recherche 100 %, mots-clés 92 %, citations 11/11 (ADR-0036) |
| P1.2 Choix de l'embedding Bedrock par la mesure | ✅ Cohere Embed v4 (`eu.`) : Hit@4 17/17, MRR 0.91 sur le jeu difficile (ADR-0037) |
| P1.3 Évaluation de Claude Haiku 4.5 / Sonnet 4.6 face à qwen3:8b | ✅ Claude Haiku 4.5 : fidélité 13/13, 1.7 s, 2.65 $ / 1000 questions (ADR-0038) |
| P1.4 Point d'entrée Lambda et limites | ✅ gestionnaire simple (ADR-0039), 30 tests ; exécution locale réussie sur Bedrock |

## P2 — Socle Terraform et données

**Livrables**
- `infra/bootstrap` : bucket d'état S3 (chiffré, versionné, accès public bloqué, `use_lockfile`).
- Conventions : versions figées, `default_tags` (Project, Environment, Owner), nommage `rag-<env>-<composant>`.
- Module `vector-store` + couche `envs/dev/data` : bucket et index S3 Vectors, paramètres SSM (contrats).
- Ingestion du corpus dans S3 Vectors.
- Contrôles : `terraform fmt`, `validate`, `tflint`, `checkov`, `terraform-docs`, pre-commit.

**Critère de fin** : `terraform plan` sans changement après `apply` ; recherche S3 Vectors identique à la recherche locale.

| Brique | Statut |
|---|---|
| P2.1 Outillage (tflint, checkov, terraform-docs, pre-commit, gitleaks, MCP Terraform HashiCorp) | ✅ ADR-0040 |
| P2.2 Bootstrap de l'état | ✅ `rag-tfstate-069295248429-eu-west-3`, état migré, « No changes » (ADR-0041) |
| P2.3 Conventions et module `vector-store` | ✅ `rag-dev-vectors` / `constitution-articles` (1536, cosinus), contrat SSM `/rag/dev/vector-store/*`, « No changes » |
| P2.4 Ingestion dans S3 Vectors | ✅ 146 vecteurs, idempotente ; équivalence avec Chroma ; agent : recherche 100 %, mots-clés 13/13 (ADR-0042) |

## P3 — API

**Livrables**
- `Dockerfile` (image de base Lambda Python 3.13), registre ECR (`infra/shared`).
- Module `rag-api` + couche `envs/dev/app` : Lambda, Function URL (auth IAM), rôle IAM au plus juste (Bedrock, S3 Vectors, SSM, journaux), plafond d'exécutions simultanées, journaux structurés.
- **Quota Lambda** : retour à la valeur par défaut (1000) par ticket au support, puis réservation : 2 en prod, 1 en dev (ADR-0026, ADR-0043).
- Premier déploiement en dev (manuel, identifiants SSO).

**Critère de fin** : une question envoyée à la Lambda (signée SigV4) renvoie une réponse sourcée ; démarrage à froid mesuré.

| Brique | Statut |
|---|---|
| P3.1 Quota Lambda | ✅ ticket au support → quota rétabli à 1000 ; réservation de **1** en dev appliquée, testée (6 requêtes simultanées → 1 traitée, 5 refusées en 429) (ADR-0043) |
| P3.2 Registre ECR (`infra/shared`) | ✅ dépôt `rag-api` (immuable, analyse à l'envoi, KMS `aws/ecr`, cycle de vie, politique Lambda `rag-*`), contrat `/rag/shared/container-registry/*`, « No changes » (ADR-0044) |
| P3.3 `Dockerfile` (image Lambda Python 3.13, ARM) | ✅ dépendances de production séparées (49 paquets sur 128), image ARM64 de 256 Mo, testée avec l'émulateur Lambda, envoyée dans ECR `rag-api:ce74cf2fd7b9` (construction reproductible ; système : 12 CVE élevées dans la base AWS, Python : 0) (ADR-0045) |
| P3.3 bis Refus sans sources | ✅ refus pur (sans citation après la phrase de refus) → phrase seule, sans sources ; évaluation inchangée (100 %, 13/13, 10/10), 42 tests (ADR-0046) |
| P3.4 Module `rag-api` + couche `envs/dev/app` | ✅ `rag-dev-api` (ARM64, 1024 Mo, image par empreinte), rôle IAM à 4 droits (Bedrock `eu-*` via profils, index S3 Vectors), Function URL IAM (non signé → 403), contrat `/rag/dev/api/*`, « No changes » (ADR-0047) |
| P3.5 Déploiement dev, requête signée, démarrage à froid | ✅ appel SigV4 (`call_api.py`) ; froid typique ~1 s d'init (7 s au tout premier) ; 209 Mo / 1024 ; `evaluate.py lambda` : 100 %, 13/13, 10/10 (ADR-0048) |

## P4 — Façade web et sécurité

**Livrables**
- Page statique (question, réponse, sources, mention de confidentialité) ; empreinte SHA-256 du corps pour les POST (OAC).
- Module `frontend` + couche `envs/dev/edge` : bucket privé, CloudFront, OAC vers S3 et vers la Function URL, WAF (limitation par IP, règles managées), forfait CloudFront si éligible.

**Critère de fin** : la démo fonctionne via l'URL CloudFront ; un appel direct à la Function URL est refusé ; un dépassement de la limite par IP est bloqué.

| Brique | Statut |
|---|---|
| P4.1 Page statique | ✅ `web/` (sans dépendance, rendu sans HTML, empreinte SHA-256 du corps), `serve_web.py` (imite CloudFront) (ADR-0049) |
| P4.2 Module `frontend` + couche `envs/dev/edge` (S3 privé, CloudFront, OAC S3 et Lambda) | ✅ `https://d2e6vd0076frv.cloudfront.net` ; accès direct S3 et Function URL → 403, POST sans empreinte → 403 ; CSP, HSTS ; « No changes » (ADR-0050) |
| P4.3 WAF (limite par IP, règles managées), forfait CloudFront | ✅ WAF 4 règles (réputation IP, 30 req./IP/5 min, OWASP, entrées malveillantes) ; forfait Free `ACTIVE` (souscrit en console, importé) ; politiques gérées, CSP en `<meta>`, `PriceClass_All` (ADR-0051) |
| P4.4 Vérifications de fin | ✅ démo dans le navigateur ; accès direct S3 et Function URL → 403 ; limite par IP : `BLOCK` par `rate-limit` après ~40 requêtes, déblocage en ~4,5 min |

## P5 — Exploitation

**Livrables**
- Module `observability` : alarmes (erreurs, latence, throttling, invocations), tableau de bord, AWS Budgets, notifications SNS par e-mail.
- **Coupe-circuit budgétaire** : *AWS Budgets Action* qui attache une politique IAM interdisant Bedrock au rôle de la Lambda au-delà d'un seuil (couche 6, ADR-0026).
- LangFuse en production : clés en SSM SecureString, environnement `prod`/`dev` distingué dans les traces.

**Critère de fin** : une erreur provoquée et un seuil budgétaire de test déclenchent une alerte ; les traces de la démo apparaissent dans LangFuse.

| Brique | Statut |
|---|---|
| P5.1 Journaux JSON natifs | ✅ champs `extra` au premier niveau, tiers en WARNING ; **correction de confidentialité** (la question était journalisée via `tool_calls`) ; image `2366dd943938` (ADR-0052) |
| P5.2 Module `observability` (alarmes, tableau de bord, SNS) | ✅ 5 métriques tirées des journaux, 6 alarmes dont coût Bedrock estimé, SNS e-mail (adresse en SSM), tableau de bord ; validé par un incident réel (ADR-0053) |
| P5.3 Budgets et coupe-circuit budgétaire | ✅ budget 20 $/mois (alertes 50 %, 80 %, prévision 100 %) ; Budgets Action automatique → `rag-dev-deny-bedrock` sur `rag-dev-api` à 100 %, `STANDBY` ; **prérequis découvert** : données de coût (Cost Explorer activé le 2026-10-20) ; **testé de bout en bout le 2026-10-21** (déclenchement, e-mail, refus IAM, réinitialisation) (ADR-0054) |
| P5.4 LangFuse en production | ✅ traces **sans contenu** (masquage vérifié en production), clés en SSM SecureString hors Terraform ; règle hors sujet (validée en local) ; image `d2613f048540` ; ⏳ trace réussie et évaluation Haiku après Bedrock (ADR-0055) |

## P6 — CI/CD

**Livrables**
- Module `github-oidc` : fournisseur OIDC et rôles de déploiement (plan en lecture seule pour les PR, déploiement pour `main`).
- Workflows GitHub Actions : contrôles et `terraform plan` sur PR ; build, déploiement dev et **évaluation** sur `main` ; prod après validation manuelle.

**Critère de fin** : une PR affiche son plan ; une régression de qualité bloque le déploiement en prod.

| Brique | Statut |
|---|---|
| P6.1 OIDC et rôles de la CI | ✅ fournisseur OIDC ; `github-rag-ci-plan` (PR, lecture seule, secrets refusés) ; `github-rag-ci-deploy` (environnement `dev`, PowerUser + IAM `rag-*`) ; vérifié par simulation IAM (ADR-0056) |
| P6.2 Workflow des pull requests (contrôles, tests, plan en commentaire) | ✅ pre-commit identique au poste + plan des 5 couches commenté dans la PR (PR #1) ; sujet OIDC immuable, verrous multi-plateformes, checkov PyPI, cache des fournisseurs, lecture des services récents pour le rôle de plan (ADR-0057) |
| P6.3 Workflow de déploiement en dev (image, Terraform, invalidation, évaluation) | ✅ `deploy-dev` sur push `develop` (environnement `dev` réservé à `develop`) : image GitOps (runner ARM), data → app → edge par plan enregistré, garde-fou `evaluate.py lambda --gate` ; 1ʳᵉ exécution : déploiement ✅, garde-fou ❌ (Bedrock suspendu, 14/14 HTTP 500) (ADR-0058) |
| P6.5 Dépendances à jour et sûres | ✅ `pip-audit` en hook (production, `--strict`) → **certifi vulnérable corrigé** (GHSA-6q48-6c7w-9gw2) ; Dependabot (actions, images, uv, Terraform, pre-commit ; groupé, délai 7 j) + alertes et PR de sécurité ; branche par défaut `develop` ; image construite à la fusion puis désignée par PR ; observability manuelle jusqu'à P7 (ADR-0059) |
| P6.4 Promotion en prod (approbation manuelle) | ✅ avec P7.5b (ADR-0067) |

## P7 — Production et audit

**Livrables**
- `envs/prod` (mêmes modules, autres valeurs) ; déploiement via la CI.
- **Audit Well-Architected** de l'infrastructure avec la compétence `audit-waf`, corrections prioritaires.
- Documentation finale : exploitation, coûts constatés, limites connues.

**Critère de fin** : la démo est en ligne en prod ; le rapport d'audit et ses suites sont documentés.

Ordre décidé le 2026-10-21 : **audit d'abord** (sur dev, mêmes modules que la future prod), corrections, puis création de la prod (dossiers `envs/prod/*`, vecteurs copiés depuis dev, première application à la main puis CI).

| Brique | Statut |
|---|---|
| P7.0 Audit Well-Architected (`audit-waf`, 12 dimensions) | ✅ **77/100, maturité 4**, aucun Critical, 1 High (SEC-F1) ; rapport : [docs/audit/2026-10-21](audit/2026-10-21/README.md) |
| P7.1a Droits de la CI bornés (SEC-F1) | ✅ limite de permissions `github-rag-ci-workload-boundary` imposée par condition, rôles gérables réduits à `rag-*-api`, refus explicites (limite, coupe-circuit, budgets) ; simulation IAM 17/17 (ADR-0060) |
| P7.1b Couche de compte (budget et coupe-circuit dev + prod) | ✅ `infra/account` (appliquée par l'administrateur) : `rag-account-monthly`, coupe-circuit `rag-account-deny-bedrock` sur les rôles lus dans les contrats des environnements, sujet SNS propre ; budget retiré de dev (ADR-0061) |
| P7.2a Identité des couches vérifiée | ✅ `scripts/check_layer_identity.py` en pre-commit (clé d'état = chemin, `environment` sans défaut = chemin, aucun `import`), `edge/imports.tf` supprimé ; contre-épreuve : copie brute vers prod refusée, 8 erreurs (ADR-0062) |
| P7.2b Modules de couche (racines réduites aux valeurs, contrats SSM factorisés) | ✅ `infra/layers/{data,app,edge,observability}`, modules `contract-publish`/`contract-read` ; racines dev : 274 → 49 lignes de `main.tf` ; blocs `moved` : 58 déplacements, aucune ressource recréée (ADR-0063) |
| P7.3 Robustesse de l'application (délais, 503, LangFuse protégé, `BadRequest`, index protégé) | ✅ délais AWS explicites (3 s / 10 s, mode standard, 2 tentatives), erreurs classées 400 / 503 + Retry-After / 500, journal, métrique et alarme `upstream_unavailable`, `flush()` protégé, `prevent_destroy` sur l'index et ECR ; 63 tests (ADR-0064) |
| P7.4 Versions et alias `live`, évaluation avant bascule | ✅ `publish = true`, alias `live` porté par la Function URL (déplacé par la CI, jamais par Terraform), `scripts/lambda-release.sh` (candidate, promote, rollback, status), évaluation de la version par son numéro avant bascule ; dev bascule toujours, prod seulement si vert (ADR-0065) |
| P7.5a Environnement prod (data, app, edge, observability) | ✅ racines recopiées (différence avec dev : clé d'état, environnement, réservation 2), même image, 146 vecteurs copiés (identiques), forfait CloudFront gratuit actif, coupe-circuit sur les deux Lambda ; https://d25h0e0qvberux.cloudfront.net (ADR-0066) |
| P7.5b Promotion en prod (= P6.4) : `deploy-prod` depuis `main`, approbation, bascule si vert | ✅ `deploy-prod` en déclenchement manuel (le clic = l'approbation : relecteurs et protection de branche indisponibles en dépôt privé gratuit), environnement `prod` réservé à `main`, image vérifiée dans ECR (jamais reconstruite), bascule seulement si vert (ADR-0067) |
| P7.6 Documentation finale (exploitation, coûts constatés, limites) | À faire |
