# Audit Well-Architected et architecture — RAG-LangChain — 2026-12-02

**Score global :** 80/100 (79,91) **Maturité globale :** 4 (Managed). Audit précédent (2026-10-23) : 76/100 (75,72), maturité 4.
**Plafonnement :** aucun, faute de constat Critical. Aucun constat High non plus.
**Mode :** statique + AWS en lecture seule (profil `rag-dev`, eu-west-3 ; CloudFront et WAF en global/us-east-1). Commit audité : `3e78d33d5f74` (`develop` + documentation E3).

Ré-audit **différentiel** après la reconstruction sur AgentCore : dev et prod en service depuis le 2026-12-01 (ADR-0089 à ADR-0101). Chaque pilier indique, pour chacun des constats du 2026-10-23, s'il est corrigé, partiellement corrigé, toujours ouvert ou sans objet, puis ajoute les constats nouveaux.

Contexte pris en compte, sans compter ces choix comme des oublis :
- démo pédagogique publique, sur un seul compte, avec un budget de 20 $ par mois et un seul mainteneur ;
- une seule région (eu-west-3, ADR-0030) ;
- filtre d'attaques de prompt volontairement en détection, à cause d'un faux positif mesuré (ADR-0096) ;
- second appelant du Runtime en dev seulement (ADR-0098) ;
- test d'intrusion hors périmètre (Q7).

## Scores par dimension

| # | Dimension | 2026-10-23 | 2026-12-02 | Maturité | Plus haute sévérité | Constats Medium / Low / Info |
|---|---|---|---|---|---|---|
| 1 | Excellence opérationnelle | 71 | **84** | 4 | Medium | 3 / 6 / 1 |
| 2 | Sécurité (×1,5) | 71 | **74** | 3 | Medium | 6 / 7 / 1 |
| 3 | Fiabilité (×1,3) | 69 | **73** | 3 | Medium | 1 / 9 / 1 |
| 4 | Efficacité des performances | 66 | **66** | 3 | Medium | 3 / 8 / 2 |
| 5 | Optimisation des coûts | 87 | **91** | 5 | Medium | 2 / 5 / 1 |
| 6 | Durabilité | 81 | **83** | 4 | Medium | 2 / 3 / 1 |
| 7 | Architecture | 78 | **87** | 4 | Low | 0 / 8 / 3 |
| 8 | Terraform | 87 | **92** | 5 | Low | 0 / 7 / 1 |
| 9 | Modularité | 63 | **70** | 3 | Medium | 5 / 8 / 2 |
| 10 | Découplage | 82 | **82** | 4 | Medium | 1 / 8 / 3 |
| 11 | Scalabilité | 88 | **88** | 4 | Medium | 2 / 5 / 2 |
| 12 | Maintenabilité | 70 | **74** | 3 | Medium | 3 / 8 / 2 |

**Constats :** 28 Medium, 82 Low, 20 Info ; aucun Critical ni High. Le seul High d'octobre (TF-F10 : secrets LangFuse dans l'état Terraform) est corrigé et vérifié.

## Ce qui a progressé

- **Excellence opérationnelle (+13)** :
  - CI de bout en bout, avec candidat évalué avant la bascule en dev ;
  - promotion de l'image servie en dev, AgentCore Evaluations et retour arrière automatique en prod ;
  - guide d'exploitation unique ;
  - parité dev/prod.
- **Architecture (+9)** : une seule architecture servie, le cœur du service sorti de l'hôte, et une vue « en service » conforme au déployé.
- **Terraform (+5)** et **Coûts (+4)** :
  - plus aucun secret dans l'état ;
  - étiquettes de coût et profils d'application ;
  - coupe-circuit étendu au BFF et au filtre, testé de bout en bout ;
  - moniteur d'anomalies du projet.
- **Modularité (+7)**, **Sécurité (+3)**, **Fiabilité (+4)**, **Maintenabilité (+4)**, **Durabilité (+2)**.

## Constats Medium consolidés, par thème

Les doublons entre piliers sont regroupés. Chaque constat n'est noté que dans son pilier principal.

| Thème | Constats | Pilier(s) |
|---|---|---|
| **La dev et la prod partagent les limites du compte** (budget, coupe-circuit, quota de Haiku, rôle de déploiement) | COST-F9, REL-F7, SCAL-F9, SCAL-F1, SEC-F4 | 05, 03, 11, 02 |
| **Protections GitHub absentes** sur un dépôt public (branches, approbateur prod) | SEC-F15, OPS-F6 | 02, 01 |
| **Droits de la CI et détection** (PowerUserAccess, suppression/recréation de rôle, ni Access Analyzer ni GuardDuty) | SEC-F1, SEC-F12, SEC-F3 | 02 |
| **Alertes** : aucune sur la façade publique ; `cedar-deny` qui sonne à chaque déploiement | OPS-F1, OPS-F11 | 01 |
| **Latence** : ni échéance de bout en bout, ni objectif ; démarrage à froid d'environ 10 s | PERF-F1, PERF-F2, PERF-F7 | 04 |
| **Coût du Runtime** : 80 % de la mémoire facturée à l'attente ; pas de cache des exemples ; fenêtre de dépassement du budget | SUS-F7, SUS-F1, COST-F2 | 06, 05 |
| **Code partagé implicite** : client du service recopié, noms de rôles, règles des articles, schéma des passages | MOD-F17, MOD-F11, DEC-F8, MOD-F13, MOD-F4 | 09, 10 |
| **Porte de qualité et scripts critiques sans tests** (porte dans le laboratoire, `copy_vectors`, ingestion) | MOD-F3, MNT-F2, MNT-F11, MNT-F4 | 09, 12 |
| **API saturable** par un ou deux visiteurs (2 exécutions en prod) | SEC-F5 | 02 |

## Feuille de route

### Gains rapides (effort faible, forte valeur)
- **SEC-F15, OPS-F6** — Protéger develop et main (ruleset : PR et contrôles requis, pas de push forcé) ; approbateur obligatoire sur l'environnement GitHub prod (S)
- **SEC-F12** — Retirer iam:CreateRole et iam:DeleteRole au rôle de déploiement ; cas ajouté au simulateur IAM (S)
- **SEC-F3** — IAM Access Analyzer ; règle EventBridge (StopLogging, DeleteTrail, CreateRole, AttachRolePolicy…) vers SNS ; GuardDuty (S)
- **COST-F9, REL-F7, DEC-F14** — Un budget et une action de coupe-circuit par environnement (étiquette Environment), le budget du compte restant le dernier filet (S)
- **SCAL-F9, SCAL-F1, SCAL-F2** — ADR de capacité : quotas lus (Haiku 4.5 à 50 req/min, commun dev/prod/évaluations) ; relèvement demandé avant tout relèvement du BFF (S)
- **OPS-F1, REL-F9** — Alarme CloudFront 5xxErrorRate et sonde planifiée de la page et de /api/health (S)
- **OPS-F11** — Ne plus laisser cedar-deny sonner à chaque déploiement (composite avec suppresseur pendant la CI, ou cas Cedar du jeu adversarial réservés à la dev) (S)
- **SUS-F7, COST-F11** — Mesurer l'écart entre questions et réduire le délai d'inactivité du Runtime (300 s) ; StopRuntimeSession après « Nouvelle conversation » (S)
- **SUS-F1, PERF-F4** — Réponses pré-calculées pour les 3 questions d'exemple de la page (S)

### Travail de fond
- **PERF-F1, DEC-F1, ARC-F11, REL-F2** — Échéance de bout en bout transmise du BFF au Runtime ; pas d'appel ni d'enregistrement en mémoire après dépassement (M)
- **PERF-F2, PERF-F7** — Objectif de latence (première question / suivantes), alarme calée dessus ; décomposer le démarrage à froid de ~10 s (M)
- **MOD-F17, MOD-F3, MNT-F2, ARC-F4** — Un client unique du service déployé ; porte de référence sortie du laboratoire dans scripts/, avec tests (S)
- **MOD-F11, DEC-F8, MOD-F13, MOD-F4** — Noms de rôles réservés publiés dans les contrats ; règles des articles et schéma des passages partagés et testés (M)
- **MNT-F11, MNT-F4** — Tests de copy_vectors (appelé par deploy-prod), de check_layer_identity et de l'ingestion S3 Vectors ; couverture mesurée (M)
- **SEC-F1, SEC-F4** — Un rôle de déploiement par environnement ; PowerUserAccess remplacé par des droits par service (M)
- **COST-F2** — Coupure automatique sur les alarmes de coût et de sessions, sans attendre la facturation (Budgets : jusqu'à ~24 h de retard) (M)
- **SEC-F5** — Limite de débit propre à /api/ask (au-delà du palier WAF gratuit) (M)

## Méthode et limites

- **12 auditeurs**, un par dimension, ont travaillé sur le même pack de contexte (`contexte/`) :
  - inventaire du dépôt ;
  - analyses : checkov 470/0, tflint 0, pip-audit 0, ruff 0, pytest 239 ;
  - instantané AWS en lecture seule du 2026-12-02.
- Les critères Well-Architected sont ancrés dans la documentation AWS (serveur MCP de documentation).
- **Couverture** de 85 à 95 % selon les piliers. **Confiance** élevée pour 01, 03, 05, 07, 08 et 09 ; moyenne pour 02, 04, 06, 10, 11 et 12.
- **Limites** :
  - la session SSO a expiré pendant une partie de l'audit, et certains contrôles en direct se sont appuyés sur l'instantané du 2 décembre ;
  - GuardDuty, Access Analyzer et le blocage public au niveau du compte n'ont pas été vérifiés en direct ;
  - mypy et la couverture de tests n'ont pas été mesurés (outils absents de l'environnement) ;
  - aucune latence réelle (percentiles) n'a été lue.
- **Coûts** : le coût définitif du 1ᵉʳ décembre est de 8,88 $. Le relevé de 2,20 $ de 18:00 était provisoire ; il est corrigé dans l'inventaire et dans `docs/architecture/10-agentcore-en-service.md`.
- **Exécution** : l'audit s'est étalé du 2 au 4 décembre. Les auditeurs ont été interrompus plusieurs fois par la limite d'usage, puis repris là où ils s'étaient arrêtés.
