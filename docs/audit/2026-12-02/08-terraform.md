# Terraform (structure et bonnes pratiques) — Audit

**Score :** 92/100  **Maturité :** 5 (Optimized)  **Couverture :** 90 %  **Confiance :** high
**Applicable :** oui

**Score précédent (2026-10-23) :** 87/100 → **actuel :** 92/100

## Charte et périmètre
Cette dimension évalue la qualité d'ingénierie du code Terraform : organisation des racines, des couches et des modules, gestion de l'état, versions et verrous, hygiène des variables et des sorties, configuration des fournisseurs, garde-fous (`lifecycle`), dépendances explicites et style. Ce ré-audit est **différentiel** : il reprend chaque constat du 2026-10-23 et examine ce que la reconstruction A → E (ADR-0089 à ADR-0101) apporte au code Terraform : retrait de la couche app et de LangFuse, prod complète sur AgentCore (7 racines par environnement), profils d'inférence d'application, moniteur d'anomalies, piste CloudTrail, promotion « candidat puis bascule » de l'endpoint `live` par Terraform, noms de politiques Cedar suffixés par l'environnement (incident D1), hook de garde des agents de code.

Hors périmètre, avec renvoi :
- le **contenu sécurité** de l'IaC (largeur des droits du rôle de déploiement, limite de permissions, politiques `Deny`) relève de **Sécurité (02)** ;
- la pertinence de l'architecture déployée relève d'**Architecture (07)** ;
- la granularité des modules relève de **Modularité (09)** ; ici, seule leur mécanique est regardée.

Mode : statique + AWS en lecture seule (profil `rag-dev`, eu-west-3). Commit audité `3e78d33`. Lus : `infra/account`, `infra/layers/{gateway,agent,observability}`, extraits ciblés des autres couches et modules, `scripts/env.sh`, `scripts/apply-layer.sh`, `scripts/everything.sh`, `scripts/check_layer_identity.py`, `.claude/hooks/guard_bash.py`, `.pre-commit-config.yaml`, `.github/dependabot.yml`, `.github/workflows/{pull-request,deploy-dev}.yml`. `terraform fmt -check -recursive infra` relancé sur la cible (code 0) ; `terraform init -backend=false` + `terraform validate` sur une **copie** de `infra/` dans un dossier temporaire (rien d'écrit dans la cible). Appels AWS en lecture seule : `s3api list-buckets`, `s3api list-object-versions` (métadonnées), `s3api get-bucket-versioning`, `s3api get-bucket-lifecycle-configuration`, `s3api get-bucket-encryption` sur le bucket d'état ; le reste vient de l'instantané `contexte/aws/`.

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| TF-F10 | High | Secrets LangFuse déchiffrés et écrits dans l'état de la couche account | Corrigé | Lecture **par couche** (`setproduct(environments, composants)`) et `with_decryption = false` (`infra/account/main.tf:14-21`) ; seule source `aws_ssm_parameters_by_path` du dépôt. Les 79 paramètres `/rag/*` sont tous de type `String`, plus aucun LangFuse (`contexte/aws/ssm-parametres.json`). Le bucket d'état a été **recréé** le 2026-11-30T15:01 (`s3api list-buckets`) : la plus ancienne version de `account/terraform.tfstate` date du 2026-11-30T15:49 (`s3api list-object-versions`), donc les copies contenant les secrets ont disparu avec l'ancien bucket. Le garde-fou automatique recommandé n'a pas été ajouté (risque résiduel faible : un seul usage, commenté). |
| TF-F11 | Medium | Rôles protégés par le coupe-circuit figés au dernier apply manuel de la couche account | Partiellement corrigé → Low | `scripts/env.sh up` réapplique `account` après chaque environnement (`scripts/env.sh:162-164`) ; dev et prod sont déployés, l'avertissement du `check` redevient significatif ; l'action budgétaire couvre les 6 rôles (`contexte/aws/budgets.json`, inventaire). Reste : le `check` ne vérifie toujours qu'« au moins un rôle » par environnement (`infra/account/main.tf:33-41`), pas l'égalité avec les rôles réels. |
| TF-F12 | Low | Conservation des journaux du Runtime par `terraform_data` + `local-exec` | Toujours ouvert | `infra/modules/agent-runtime/main.tf:224-232` ; `log_retention_days` toujours non validé (`infra/modules/agent-runtime/variables.tf:103-107`) ; même schéma hors plan pour `aws/spans` dans `scripts/env.sh:167`. |
| TF-F13 | Low | Noms de rôles réservés d'une couche à l'autre, sans vérification croisée | Toujours ouvert | `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `infra/layers/agent/main.tf:122`, `infra/account/main.tf:250-254` ; `scripts/check_layer_identity.py` n'a que ses trois règles (`:6-12`). |
| TF-F14 | Low | Destruction et reconstruction intégrales non mises à jour pour le dépôt ECR `rag-agent` | Corrigé | Dépôt de l'agent supprimé par l'API puis retiré de l'état (`scripts/everything.sh:141-148`) ; images reconstruites depuis `infra/envs/*/agent/terraform.tfvars` et `Dockerfile.runtime` (`scripts/everything.sh:203-217`). Reconstruction réellement menée le 2026-11-30 (bucket d'état et piste recréés ce jour-là, `s3api list-buckets`). |
| TF-F15 | Low | Dependabot ignore la racine `account` et les couches | Corrigé | `.github/dependabot.yml:46` liste `/infra/account` et `/infra/layers/*` (commit `ee24db5`) ; les 38 verrous figent tous `aws 6.74.0`. |
| TF-F6 | Low | Couplage implicite entre couches : délais et choix de la fonction servie | Toujours ouvert | `origin_read_timeout = 30` en dur (`infra/modules/frontend/main.tf:170`) face à un BFF réglable jusqu'à 60 s (`infra/modules/bff/variables.tf:34-43`) ; `function_timeout_seconds` toujours non transmis (`infra/layers/observability/main.tf:57-70`). La variable `api_component` a disparu des `terraform.tfvars`, mais le littéral `"bff"` est répété dans deux couches (`infra/layers/edge/main.tf:17`, `infra/layers/observability/main.tf:12`). |
| TF-F7 | Low | Partition « aws » écrite en dur | Toujours ouvert | 42 littéraux `"arn:aws:` dans `infra/**/*.tf` (par exemple `infra/account/main.tf:187-188`, `infra/layers/gateway/main.tf:12`, `infra/layers/agent/main.tf:62`) ; `aws_partition` adopté par `infra/modules/budget-guard/main.tf:7-11` en plus de `github-oidc`, sans généralisation. |
| TF-F8 | Low | Couverture CI incomplète : bootstrap jamais planifié, pas de détection de dérive | Toujours ouvert | Matrice de 16 couches sans `bootstrap` (`.github/workflows/pull-request.yml:71`) ; aucun `schedule` dans `.github/workflows/`. Atténuation : les 14 couches d'environnement sont désormais appliquées par la CI (`.github/workflows/deploy-dev.yml:149-170`, `deploy-prod.yml`), seuls account, shared et bootstrap restent manuels. |
| TF-F9 | Info | Fichiers de verrouillage commités dans les modules et les couches | Partiellement corrigé | Toujours 22 verrous de modules et de couches commités (`git ls-files`), mais désormais suivis par Dependabot (`.github/dependabot.yml:46`) et alignés sur `aws 6.74.0` : le risque de divergence a disparu, l'artefact reste. |

Bilan : **3 corrigés** (dont le High TF-F10), **2 partiellement corrigés**, **5 toujours ouverts** (tous Low), 0 sans objet. **1 nouveau constat** (TF-F16, Low).

## Points forts
- **Contrats lus par couche et sans déchiffrement.** La couche account ne lit plus que `/rag/<env>/{agent,tools,bff}`, `with_decryption = false`, avec le constat d'audit cité en commentaire ; l'état ne contient plus de secret, et l'ancien bucket a disparu avec ses versions. — _preuves : `infra/account/main.tf:14-21`, `contexte/aws/ssm-parametres.json`, `s3api list-object-versions rag-tfstate-069295248429-eu-west-3 (plus ancienne version 2026-11-30)`_
- **Modèle « module de couche » appliqué aux deux environnements.** 14 racines `infra/envs/{dev,prod}/*` réduites à backend, fournisseurs, identité et valeurs ; 17 couches conformes au contrôle d'identité. — _preuves : `infra/envs/prod/agent/main.tf`, `scripts/check_layer_identity.py:35-64`, `.pre-commit-config.yaml:51-53`_
- **Incident Cedar corrigé de façon idiomatique.** Nom suffixé par l'environnement **et** `create_before_destroy` pour qu'un outil ne soit jamais sans politique pendant le remplacement (Cedar refuse par défaut) ; la cause (unicité dans le compte) est écrite dans le code. — _preuves : `infra/layers/gateway/main.tf:116-141`, commit `42e2707`_
- **Promotion de l'endpoint `live` entièrement par Terraform.** L'agent est appliqué avec `live` figé sur la version servie (`TF_VAR_endpoint_version`), le candidat est évalué sur `DEFAULT`, puis un second apply bascule `live` : aucun appel API hors état, donc pas de dérive. — _preuves : `.github/workflows/deploy-dev.yml:156-159`, `.github/workflows/deploy-dev.yml:241`, `infra/modules/agent-runtime/main.tf:184-189`_
- **Invariants d'environnement validés en entrée.** Seule la dev accepte un second appelant du Runtime ; `environments` d'account limité à dev/prod ; seuils positifs. — _preuves : `infra/layers/agent/variables.tf:50-58`, `infra/account/variables.tf:13-22`, `infra/account/variables.tf:48-68`_
- **Application vérifiable et outillage de reconstruction à jour.** Plan enregistré puis application de **ce** plan, en CI comme en local ; `env.sh up` termine par la couche account ; `everything.sh` traite le dépôt de l'agent et reconstruit ses images depuis leur commit. — _preuves : `scripts/apply-layer.sh:18-44`, `scripts/env.sh:54-84`, `scripts/env.sh:162-164`, `scripts/everything.sh:141-148`, `scripts/everything.sh:203-217`_
- **Garde-fou des agents de code sur Terraform.** Le hook refuse `destroy`, `apply -destroy`, `state rm|mv|push`, `force-unlock` et tout `apply` hors de la dev (prod, account, shared, bootstrap), y compris via `apply-layer.sh`. — _preuves : `.claude/hooks/guard_bash.py:22-25`, `.claude/hooks/guard_bash.py:37-59`, `.claude/settings.json:5-15`_
- **Fausse dérive évitée en connaissance de cause.** Spécification du moniteur d'anomalies écrite telle que l'API la relit (`user:Project`, clés nulles), après une dérive constatée. — _preuves : `infra/account/main.tf:129-144`_
- **État bien protégé.** Bucket versionné, versions non courantes expirées à 90 jours, SSE-S3, verrou natif `use_lockfile` ; une clé par couche (17 états). — _preuves : `infra/account/backend.tf:3-9`, `s3api get-bucket-versioning (Enabled)`, `s3api get-bucket-lifecycle-configuration (NoncurrentDays 90)`, `s3api list-objects-v2`_
- **Outils propres.** `terraform fmt -check -recursive infra` : code 0. `terraform validate` : « Success! » sur 37 des 38 dossiers ; `infra/layers/edge` attend un fournisseur à alias et est exclu à dessein, validé à travers ses racines (`.pre-commit-config.yaml:31-32`). tflint : aucun constat (`contexte/tflint.txt`). checkov : 470 réussis, 0 échec, 93 exceptions motivées (`contexte/checkov-summary.txt`). Verrous : `aws 6.74.0` partout.

## Faiblesses / constats

### [Low] TF-F16 — Unicité des noms à l'échelle du compte non vérifiée avant l'apply (incident Cedar D1)
- **Preuves :** commit `42e2707` (« ConflictException sur un moteur Cedar vide, les noms get_article et search_constitution étant déjà pris par la dev ») ; correction `infra/layers/gateway/main.tf:119-121`. Le plan de `envs/prod/gateway` figurait déjà dans la matrice des PR (`.github/workflows/pull-request.yml:71`) sans rien détecter : un conflit de nom n'apparaît qu'à la création. `scripts/check_layer_identity.py:6-12` ne vérifie que la clé d'état, `environment` et l'absence d'`import`.
- **Impact :** la convention `${project}-${environment}` est respectée partout ailleurs (mémoire, Runtime, profils d'inférence, Gateway, rôles), mais rien ne l'impose : une nouvelle ressource dont le nom est unique dans le compte, et non dans son conteneur, ne sera découverte qu'au premier apply du second environnement, en prod. Ici l'échec a été bruyant et sans effet sur les visiteurs.
- **Recommandation :** ajouter à `check_layer_identity.py` une règle sur `infra/layers/**` et `infra/modules/**` : tout attribut `name` littéral d'une ressource doit dériver de `var.environment`, `local.prefix` ou `var.name` (liste blanche pour les noms locaux à un parent : politiques inline, cibles, règles WAF).
- **Solution alternative :** aucune meilleure à cette échelle (un plan ne peut pas voir ce conflit).

### [Low] TF-F11 — Le `check` du coupe-circuit ne compare pas aux rôles réels _(partiellement corrigé, rétrogradé de Medium)_
- **Preuves :** `infra/account/main.tf:33-41` (`anytrue` : au moins un rôle par environnement) ; réapplication en fin de `scripts/env.sh up` (`scripts/env.sh:162-164`) ; mais `deploy-dev`/`deploy-prod` ne réappliquent pas account (account reste manuel, `.github/workflows/deploy-dev.yml:11-12`).
- **Impact :** les noms de rôles étant stables, un rôle recréé par la CI reste couvert. Seul un **nouveau** composant appelant Bedrock, déployé par la CI, échapperait au coupe-circuit jusqu'au prochain apply d'account ; le `check` ne le signalerait pas si l'environnement a déjà un rôle protégé.
- **Recommandation :** `data "aws_iam_roles"` sur les motifs de la limite et assertion « tous dans `local.protected_roles` » ; plan d'account dans la future détection de dérive (TF-F8).
- **Solution alternative :** voir le rapport du 2026-10-23 (politique de refus attachée par chaque couche).

### [Low] TF-F12 — Effets de bord hors plan sur la conservation des journaux _(toujours ouvert)_
- **Preuves :** `infra/modules/agent-runtime/main.tf:224-232` ; `infra/modules/agent-runtime/variables.tf:103-107` (sans validation) ; `scripts/env.sh:167` (`aws/spans`, 7 jours, hors Terraform).
- **Impact :** inchangé : dépendance à l'AWS CLI et aux identifiants ambiants, invisible au plan, valeur invalide découverte à l'apply.
- **Recommandation :** valider `log_retention_days` contre les valeurs acceptées par CloudWatch Logs ; vérifier ces conservations dans la détection de dérive.
- **Solution alternative :** aucune meilleure tant qu'AgentCore et X-Ray créent eux-mêmes ces groupes.

### [Low] TF-F13 — Noms de rôles réservés d'une couche à l'autre, sans vérification croisée _(toujours ouvert)_
- **Preuves :** `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `infra/layers/agent/main.tf:122`, `infra/account/main.tf:250-254`.
- **Impact :** inchangé ; TF-F16 montre que la question des noms partagés n'est pas théorique.
- **Recommandation :** module `naming` ou règle de cohérence dans `check_layer_identity.py` (à regrouper avec TF-F16).
- **Solution alternative :** publier les noms réservés dans le contrat `shared`.

### [Low] TF-F6 — Couplage implicite entre couches : délais et fonction servie _(toujours ouvert)_
- **Preuves :** `infra/modules/frontend/main.tf:170`, `infra/modules/bff/variables.tf:34-43`, `infra/layers/observability/main.tf:57-70`, `infra/layers/edge/main.tf:17`, `infra/layers/observability/main.tf:12`.
- **Impact :** un BFF réglé au-delà de 30 s serait coupé par CloudFront, avec une alarme de latence au mauvais seuil.
- **Recommandation :** publier `timeout` dans le contrat `bff` et le consommer dans edge et observability ; publier la fonction servie dans le contrat edge.
- **Solution alternative :** aucune meilleure.

### [Low] TF-F7 — Partition « aws » écrite en dur _(toujours ouvert)_
- **Preuves :** 42 occurrences de `"arn:aws:` dans `infra/**/*.tf`, par exemple `infra/account/main.tf:187-188`, `infra/layers/agent/main.tf:62`, `infra/layers/gateway/main.tf:12` ; `data "aws_partition"` seulement dans `infra/modules/budget-guard/main.tf:7` et `github-oidc`.
- **Impact :** faible (aucune autre partition visée), convention incohérente.
- **Recommandation :** `aws_partition` dans les couches et modules qui construisent des ARN.
- **Solution alternative :** aucune.

### [Low] TF-F8 — Ni plan de `bootstrap`, ni détection de dérive planifiée _(toujours ouvert)_
- **Preuves :** `.github/workflows/pull-request.yml:71` ; aucun `schedule` dans `.github/workflows/`.
- **Impact :** atténué (les couches d'environnement sont appliquées par la CI à chaque fusion), mais une dérive sur account, shared ou bootstrap, et sur les effets de bord de TF-F12, reste invisible.
- **Recommandation :** `bootstrap` dans la matrice ; workflow hebdomadaire `plan -detailed-exitcode` sur toutes les couches avec le rôle de plan.
- **Solution alternative :** aucune.

### [Info] TF-F9 — Verrous commités dans les modules et les couches _(partiellement corrigé)_
- **Preuves :** 22 fichiers `infra/modules/*/.terraform.lock.hcl` et `infra/layers/*/.terraform.lock.hcl` ; `.github/dependabot.yml:46`.
- **Impact :** aucun sur le comportement ; désormais alignés par Dependabot.
- **Recommandation :** documenter le choix (commentaire `.gitignore:25`) ou les ignorer.
- **Solution alternative :** aucune.

> Renvois vers Sécurité (02), non notés ici : largeur des droits du rôle de déploiement de la CI, qui applique désormais les couches prod.

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| TF-01 | Organisation standard des modules, modules composables | Met | 14 modules et 7 couches au format standard avec README (`git ls-files infra`) ; racines d'identité seule (`infra/envs/prod/agent/main.tf`) ; couches composant modules et contrats (`infra/layers/agent/main.tf:13-45`, `infra/layers/agent/main.tf:101-142`) |
| TF-02 | État distant verrouillé, jamais commité, segmenté | Met | `use_lockfile` + `encrypt` (`infra/account/backend.tf:3-9`) ; `*.tfstate` ignorés (`.gitignore:25-28`) ; 17 clés d'état (`s3api list-objects-v2`) ; versionnage et expiration (`s3api get-bucket-versioning`, `get-bucket-lifecycle-configuration`) |
| TF-03 | Versions contraintes ; verrous commités | Met | `>= 1.10.0, < 2.0.0` et `~> 6.69` (`infra/account/versions.tf:3-9`) ; 38 verrous à `aws 6.74.0` ; Dependabot sur toutes les racines (`.github/dependabot.yml:46`) |
| TF-04 | Variables typées, décrites, validées ; défauts sains | Partial | Validations d'invariants (`infra/layers/agent/variables.tf:50-58`, `infra/account/variables.tf:13-22`) ; restent non validées `log_retention_days`, `idle_session_timeout_s`, `max_lifetime_s`, `endpoint_version` (`infra/modules/agent-runtime/variables.tf:58-80`, `:103-107`), `trail_retention_days` (`infra/account/variables.tf:70-74`) |
| TF-05 | Sorties documentées ; secrets `sensitive` ; aucun secret dans l'état | Met | Contrats lus sans déchiffrement (`infra/account/main.tf:16-21`) ; aucun SecureString sous `/rag` (`contexte/aws/ssm-parametres.json`) ; adresse d'alerte gardée sensible (`infra/account/main.tf:97`) ; anciennes versions d'état disparues avec le bucket recréé (`s3api list-object-versions`) |
| TF-06 | `fmt` propre et `validate` réussi | Met | `terraform fmt -check -recursive infra` code 0 ; `validate` « Success! » sur 37/38 dossiers, `infra/layers/edge` exclu à dessein (`.pre-commit-config.yaml:31-32`) ; `contexte/tflint.txt` vide |
| TF-07 | Pas d'ID de compte, de région ni d'ARN en dur | Partial | Compte et région par sources de données (`infra/account/main.tf:43-44`, `infra/layers/agent/main.tf:5-10`) ; partition en dur (TF-F7) ; compte dans `backend.tf` (contrainte de Terraform) |
| TF-08 | DRY via modules et `for_each` ; aucune ressource non gérée évitable | Met | `for_each` sur `setproduct` (`infra/account/main.tf:17`) ; `dynamic` (`infra/account/main.tf:389-406`) ; contrats `contract-read`/`contract-publish` ; ressources hors état inévitables et documentées (`infra/account/main.tf:170-175`) |
| TF-09 | `count`/`for_each` bien employés | Met | `for_each` sur ensembles stables (`infra/layers/gateway/main.tf:117`, `infra/modules/agent-runtime/main.tf:225`) ; bascules 0/1 avec `try()` (`infra/layers/gateway/main.tf:157`) |
| TF-10 | Dépendances explicites ; pas de bug d'ordre caché | Partial | `depends_on` motivés (`infra/account/main.tf:109`, `:146`, `:217`, `infra/layers/gateway/main.tf:134`) ; dépendances inter-couches invisibles : TF-F6, TF-F11, TF-F13 |
| TF-11 | `lifecycle` délibérés sur ressources critiques | Met | `create_before_destroy` sur les politiques Cedar (`infra/layers/gateway/main.tf:138-140`) ; `prevent_destroy` sur état, index, ECR (inchangés) ; outillage de destruction aligné (`scripts/everything.sh:128-148`) |
| TF-12 | Étiquetage `default_tags` ; nommage cohérent | Met | `default_tags` avec `Component` (`infra/account/providers.tf:4-12`) ; étiquettes activées pour les coûts (`infra/account/main.tf:117-122`) ; préfixe `${project}-${environment}` (`infra/layers/agent/main.tf:8`) ; exception corrigée : TF-F16 |
| TF-13 | Rôles assumés au moindre privilège ; pas d'identifiants long terme | Met | Fournisseurs sans identifiants (`infra/account/providers.tf:1-2`) ; OIDC en CI (`.github/workflows/deploy-dev.yml`, `role-to-assume`) ; hook de garde (`.claude/hooks/guard_bash.py:22-59`). Largeur des droits : renvoi 02 |
| TF-14 | Contrôles CI de l'IaC | Met | pre-commit (`.pre-commit-config.yaml:28-53`) ; plans de 16 couches (`.github/workflows/pull-request.yml:71-96`) ; plan enregistré puis appliqué (`scripts/apply-layer.sh:18-44`). Lacunes : TF-F8 |

Calcul : (1,5 + 2,0 + 1,5 + 0,5 + 1,5 + 1,0 + 0,5 + 1,0 + 1,0 + 0,25 + 1,0 + 1,0 + 1,0 + 0,5) / 15,5 = 14,25 / 15,5 = **91,9**, arrondi à **92**.

Évolution par critère depuis le 2026-10-23 : TF-05 (Partial → Met, TF-F10 corrigé et vérifié sur AWS) progresse ; les autres sont inchangés.

## Améliorations priorisées
| priorité | action | effort |
|----------|--------|--------|
| P2 | Règle de nommage dans `check_layer_identity.py` : noms dérivés de l'environnement, noms de rôles réservés cohérents entre couches (TF-F16, TF-F13) | S |
| P2 | Plan hebdomadaire de dérive sur toutes les couches, `bootstrap` et `account` compris, avec contrôle des conservations hors plan (TF-F8, TF-F11, TF-F12) | S |
| P3 | `check` d'account comparé aux rôles réels (`data "aws_iam_roles"`) (TF-F11) | S |
| P3 | Publier `timeout` (contrat bff) et la fonction servie (contrat edge), les consommer dans edge et observability (TF-F6) | S |
| P3 | Valider `log_retention_days`, `idle_session_timeout_s`, `max_lifetime_s`, `trail_retention_days` ; `aws_partition` (TF-04, TF-F7, TF-F12) | S |
| P4 | Documenter ou ignorer les verrous des modules et couches (TF-F9) | S |

## Notes et hypothèses
- **Couverture d'environ 90 %.** Lecture complète d'account, gateway, agent, des scripts et des workflows ; lecture ciblée (recherches) pour les autres couches et modules, déjà lus en entier le 2026-10-23 et peu modifiés depuis hors retrait de la couche app. Aucun `plan` (il aurait demandé l'état distant) : la dérive réelle n'est pas mesurée.
- `terraform validate` a d'abord échoué sur les trois dossiers gateway de la copie temporaire : la copie ne contenait pas `src/rag_tools/tool_schemas.json`, lu par `file()` (`infra/layers/gateway/main.tf:44`). Avec ce fichier, « Success! » : artefact de l'audit, pas un défaut.
- TF-F10 : le contenu des états n'a pas été lu (seulement les métadonnées des versions) ; la correction est établie par le code, le type des paramètres et la recréation du bucket d'état.
- Contexte respecté, non compté comme oubli : compte unique, région unique, account/shared/bootstrap manuels par choix (la CI ne doit pas désarmer ce qui la surveille), second appelant du Runtime en dev seulement (ADR-0098).
