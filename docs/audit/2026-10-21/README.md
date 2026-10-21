# Audit Well-Architected et architecture — RAG-LangChain — 20261021-103808 (UTC)

**Note globale :** 77/100  **Maturité globale :** 4 (Managed)
**Plafonnement :** aucun (0 constat Critical)
**Mode :** statique (aucun appel AWS en direct)  **Commit audité :** `69d8a094a348` (develop)
**Contexte :** démo RAG publique, budget < 20-30 €/mois, un compte AWS, **dev seul déployé** ; audit fait **avant** la création de la prod (mêmes modules), pour corriger avant de dupliquer.

## Notes par dimension

| # | Dimension | Note | Maturité | Sévérité max | Applicable | Poids |
|---|---|---|---|---|---|---|
| 1 | Excellence opérationnelle | 68 | 3 | Medium | oui | 1,0 |
| 2 | Sécurité | 75 | 4 | **High** | oui | 1,5 |
| 3 | Fiabilité | 65 | 3 | Medium | oui | 1,3 |
| 4 | Efficacité des performances | 76 | 4 | Medium | oui | 1,0 |
| 5 | Optimisation des coûts | 89 | 4 | Medium | oui | 1,0 |
| 6 | Durabilité | 86 | 4 | Medium | oui | 1,0 |
| 7 | Architecture | 81 | 4 | Medium | oui | 1,0 |
| 8 | Terraform | 85 | 4 | Medium | oui | 1,0 |
| 9 | Modularité | 65 | 3 | Medium | oui | 1,0 |
| 10 | Découplage | 73 | 3 | Medium | oui | 1,0 |
| 11 | Scalabilité | 91 | 5 | Medium | oui | 1,0 |
| 12 | Maintenabilité | 70 | 3 | Medium | oui | 1,0 |

Calcul : Σ(note × poids) / Σ(poids) = 981 / 12,8 = 76,6 → **77**.

**Ce qui est déjà solide :** coût (tout à l'usage, coupe-circuit testé de bout en bout), scalabilité (sans état, plafonds paramétrés), Terraform (états séparés et verrouillés, plan enregistré puis appliqué, outils propres), CI sans clé (OIDC à sujet immuable), origine privée (Function URL AWS_IAM + OAC), journaux et traces sans contenu, dépendances figées et suivies.

**Ce qui tire vers le bas :** la fiabilité face au fournisseur de modèles (délais, nouvelles tentatives, disjoncteur), le déploiement en place sans alias, la duplication qui rendrait la copie vers la prod risquée, et la frontière floue entre le laboratoire et le garde-fou de production.

## Constats Critical et High

| id | sévérité | dimension | titre | preuve |
|---|---|---|---|---|
| SEC-F1 | High | Sécurité | Le rôle de déploiement CI peut s'octroyer des droits équivalents administrateur (CreateRole, UpdateAssumeRolePolicy, PutRolePolicy, PassRole sur `rag-*` sans limite de permissions ; peut aussi détacher le coupe-circuit) | `infra/modules/github-oidc/main.tf:122-151` ; ADR-0056 (risque résiduel déjà identifié) |

Aucun constat Critical.

## Thèmes transverses (dédoublonnés)

Le même problème est souvent relevé par plusieurs dimensions. Il est **noté une seule fois**, dans la dimension la plus pertinente (en gras), et cité dans les autres.

| Thème | Constats | Sévérité retenue |
|---|---|---|
| A. Délais et nouvelles tentatives du SDK non bornés (60 s, mode legacy) face aux 30 s de la Lambda | **REL-F2**, PERF-F1, DEC-F1, SCAL-F3 | Medium |
| B. Bedrock dépendance dure : pas de disjoncteur, 500 générique, pas de mode dégradé | **REL-F1**, DEC-F1 (alt.), SCAL-F3 | Medium |
| C. Compte unique : budget et coupe-circuit du compte déclarés dans la couche dev ; un seul rôle de déploiement | **ARC-F2**, MOD-F7, TF-F4, COST-F1, REL-F7, SEC-F4, SCAL-F2 | Medium |
| D. Garde-fou qualité de la CI logé dans le laboratoire, non testé, installé avec les dépendances du labo et le rôle de déploiement | **MOD-F3**, ARC-F4, MNT-F2, SEC-F2, SUS-F4 | Medium |
| E. Déploiement en place sur `$LATEST`, garde-fou après mise en service, sans alias ni retour arrière rapide | **REL-F4**, OPS-F2 | Medium |
| F. Chemin public (CloudFront, OAC, WAF, page) ni sondé ni alarmé | **OPS-F1**, REL-F9, ARC-F5 | Medium |
| G. Index S3 Vectors : remplacement destructif possible, contenu géré à la main, non versionné | **REL-F3**, ARC-F3, TF-F5 | Medium |
| H. Racines `envs/dev/*` à copier pour la prod : clé d'état et environnement en dur, bloc `import` dev, câblage applicatif épais, contrats SSM recopiés | **TF-F1**, **TF-F2**, **MOD-F2**, TF-F3, MOD-F1, DEC-F3 | Medium |
| I. Envoi LangFuse synchrone et non protégé sur le chemin de chaque réponse | **REL-F8**, DEC-F2, ARC-F6, PERF-F6 | Low |
| J. Délai de 30 s et autres invariants dupliqués entre couches | **TF-F6**, PERF-F3, DEC-F4, MOD-F8, OPS-F7 | Low |
| K. Dérive : couches appliquées hors pipeline, pas de plan planifié | **OPS-F3**, TF-F8, DEC-F6 | Medium |
| L. Mémoire Lambda 1024 Mo pour 209 Mo utilisés, non réglée par mesure | **COST-F3**, SUS-F2, PERF-F5 | Low |
| M. Aucun cache des réponses (exemples fixes, embedding « ARTICLE N ») | **SUS-F1**, PERF-F4, SUS-F5 | Medium |
| N. Quotas Bedrock (TPM, RPM, tokens par jour) non inventoriés, pas de modèle de capacité | **SCAL-F1**, REL-F6 | Medium |
| O. Pas d'objectif de latence (SLO) ; alarme p95 à 20 s pour 2 s mesurées | **PERF-F2**, OPS-F8 | Medium |

Constats propres à une seule dimension (sélection) : SEC-F3 contrôles de détection absents (CloudTrail, GuardDuty, Access Analyzer) ; SEC-F5 un visiteur peut saturer l'API (concurrence 1) ; COST-F2 fenêtre de dépassement du coupe-circuit (délai de facturation de Budgets) ; OPS-F4 pas de runbook ; ARC-F1 vue d'architecture 07 périmée ; MNT-F1 aucune analyse statique Python ; MNT-F3 `ValueError` utilisé comme erreur client ; MNT-F4 ingestion destructive non testée.

## Feuille de route des corrections

Ordre : sévérité, puis rapport effort/impact, en tenant compte de la décision « corriger avant de dupliquer en prod ».

### 1. Avant de créer la prod (bloquant pour P7)

| prio | action | constats | effort |
|---|---|---|---|
| P1 | Limite de permissions imposée (`iam:PermissionsBoundary`) sur la gestion des rôles `rag-*` par la CI ; refus de détacher `rag-*-deny-bedrock` et de modifier les budgets | SEC-F1 | M |
| P1 | Couche de compte (`infra/account`) : budget et coupe-circuit protégeant les rôles dev **et** prod ; `deploy_environments` paramétrable ; un rôle (ou une condition) par environnement, relecteurs obligatoires sur l'environnement GitHub `prod` | ARC-F2, MOD-F7, TF-F4, SEC-F4, REL-F7 | M |
| P1 | Racines prêtes à copier : backend partiel (clé calculée), `environment` obligatoire et validé, suppression de `imports.tf`, câblage applicatif remonté dans un module, module de contrat SSM | TF-F1, TF-F2, MOD-F2, TF-F3, MOD-F1 | M |
| P1 | Lambda versionnée avec alias `live` servi par la Function URL ; évaluation de la nouvelle version **avant** bascule ; retour arrière = repointer l'alias | REL-F4, OPS-F2 | M |
| P1 | Délais et nouvelles tentatives explicites (Bedrock, S3 Vectors), budget de temps par requête ; erreurs classées (503 + Retry-After, « service en pause ») ; `flush()` LangFuse protégé et borné ; exception métier `BadRequest` | REL-F2, REL-F1, REL-F8, MNT-F3 | S |
| P1 | Index S3 Vectors protégé (`prevent_destroy` ou refus des plans *replace*), modèle d'ingestion lu dans le contrat | REL-F3, TF-F5, ARC-F3 | S |
| P2 | Garde-fou sorti du laboratoire (`rag_app` ou `tools/`), testé ; job d'évaluation avec un rôle dédié (InvokeFunctionUrl seulement) et les seules dépendances utiles | MOD-F3, ARC-F4, MNT-F2, SEC-F2, SUS-F4 | S |
| P2 | Alarme CloudFront `5xxErrorRate` et sonde planifiée du chemin public (page + `/api/health`), vérification par CloudFront après déploiement | OPS-F1, REL-F9, ARC-F5 | S |

### 2. Gains rapides (faible effort, à faire pendant P7)

- Contrôles de détection : trail CloudTrail (événements de gestion), IAM Access Analyzer (gratuit), GuardDuty avec alerte SNS (coût à mesurer) — SEC-F3
- Plan planifié de détection de dérive sur toutes les couches (bootstrap compris) — OPS-F3, TF-F8
- Délai de la fonction publié dans le contrat app et lu par edge et observability — TF-F6, PERF-F3
- ruff (lint + format) en pre-commit — MNT-F1
- Vue d'architecture 07 et document 08 mis à jour — ARC-F1
- Classe de prix CloudFront conditionnée au forfait ; détection d'anomalies de coûts en Terraform — COST-F5, COST-F6
- `uv` 0.13.4 dans les workflows ; groupes uv minimaux par job — MNT-F6

### 3. Travail structurel

- Coupure rapide sur l'alarme de coût estimé (EventBridge → SSM Automation) en plus de Budgets — COST-F2
- Runbook d'exploitation (une section par alarme, procédures) — OPS-F4 (= P7.6)
- Tests de l'ingestion S3 Vectors et couverture mesurée — MNT-F4
- Schéma des métadonnées (`schema.py`) ; port d'écriture du store — MOD-F4, MOD-F5
- Rangement du laboratoire (`lab/`) — MNT-F8
- À terme : un compte prod séparé dans l'organisation existante (alternative de ARC-F2, COST-F1, SEC-F4)

### 4. Dès le rétablissement de Bedrock (mesures impossibles aujourd'hui)

- Quotas Bedrock inventoriés, ADR de capacité, réservation de prod déduite — SCAL-F1, REL-F6
- SLO de latence et seuil de latence dans le garde-fou — PERF-F2, OPS-F8
- Lambda Power Tuning (512 à 1536 Mo) — COST-F3, SUS-F2, PERF-F5
- Essai de charge court, plafonné en budget — SCAL-F1, PERF-F5
- Réponses pré-calculées pour les questions d'exemple, mesure du taux de répétition — SUS-F1, PERF-F4

## Méthode et limites

- **12 auditeurs indépendants**, un par dimension, chacun avec sa grille de critères pondérée, en lecture seule ; synthèse par l'orchestrateur. Détail par dimension : fichiers `01-…md` à `12-…md` ; données brutes : `summary.json`.
- **Contexte partagé** (`contexte/` : inventaire et résumés ; les sorties brutes des scanners ne sont pas versionnées, elles se régénèrent) : scans relancés une fois : checkov 3.3.20 (Terraform 251/0, 49 exceptions motivées ; Dockerfile 43/0 ; GitHub Actions 156/0), tflint 0 avertissement sur 14 répertoires, terraform fmt et validate propres, pip-audit (production 0 vulnérabilité ; groupe `local` : chromadb 1.5.9, 5 avis), actionlint, shellcheck, pytest 50/50. trivy et tfsec absents.
- **Ancrage documentaire** : les piliers WAF citent la documentation AWS officielle (serveur MCP AWS) ; URL dans les preuves.
- **Limites** : mode statique — configuration déployée, quotas réels, réglages GitHub (protection de branche, environnement `dev`), MFA racine et blocage public au niveau du compte **non vérifiés**. Bedrock suspendu sur le compte depuis le 2026-10-19 : non compté comme défaut de conception ; mesures de latence et de coût reprises des ADR. Couverture par dimension 85 à 95 %, confiance surtout « medium ».
- **Dédoublonnage** : 94 constats bruts (1 High, 35 Medium, 46 Low, 12 Info) ; les thèmes ci-dessus les regroupent. Les notes par dimension restent celles des auditeurs (chacun a déjà évité le double comptage en renvoyant aux autres dimensions).
- **Risques acceptés** : un risque documenté (ADR, exception checkov motivée) reste un constat s'il est réel, avec une sévérité tenant compte du contexte (démo, budget).
