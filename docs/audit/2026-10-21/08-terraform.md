# Terraform (structure et bonnes pratiques) — Audit

**Score :** 85/100  **Maturité :** 4 (Managed)  **Couverture :** 95 %  **Confiance :** high
**Applicable :** oui

## Charte et périmètre
Cette dimension évalue la qualité d'ingénierie du code Terraform : organisation des dépôts et des modules, gestion de l'état, versions, hygiène des variables et des sorties, configuration des fournisseurs, garde-fous (lifecycle) et style. Elle porte une attention particulière à la **duplication prévue de `infra/envs/dev/*` vers `infra/envs/prod/*`** (ADR-0028, roadmap P7), c'est-à-dire aux valeurs propres à dev écrites en dur, aux clés de backend et aux noms.

Hors périmètre, avec renvoi :
- le **contenu sécurité** de l'IaC (largeur des droits IAM, par exemple `PowerUserAccess` sur le rôle de déploiement, ou l'exposition publique) relève de **Sécurité (02)** ;
- la pertinence de l'architecture déployée relève d'**Architecture (07)** ;
- la philosophie de granularité et de réutilisation des modules relève de **Modularité (09)**. Ici, on ne regarde que leur mécanique.

Mode : statique, sans appel AWS. Les 14 répertoires Terraform ont été lus en entier (bootstrap, shared, 4 couches dev, 8 modules), ainsi que `.tflint.hcl`, `.pre-commit-config.yaml`, `scripts/apply-layer.sh`, les deux workflows, `.github/dependabot.yml` et les ADR 0027, 0028 et 0054. `terraform fmt -check -recursive` et `terraform validate` ont été relancés en local, sur des répertoires déjà initialisés, sans `init` et sans toucher à l'état. Les sorties checkov et tflint du dossier de contexte ont aussi été exploitées.

## Points forts
- **État distant exemplaire pour la taille du projet.** Backend S3 avec verrouillage natif `use_lockfile` et chiffrement. Le bucket d'état est versionné, protégé par `prevent_destroy`, refuse le transport non chiffré (TLS obligatoire), bloque tout accès public, désactive les ACL et fait expirer ses anciennes versions. — _preuves : `infra/bootstrap/backend.tf:4-10`, `infra/bootstrap/main.tf:20-22`, `infra/bootstrap/main.tf:25-30`, `infra/bootstrap/main.tf:57-73`, `infra/bootstrap/main.tf:76-101`_
- **Un état par couche et par environnement.** Les couches communiquent par **contrats SSM**, sans `terraform_remote_state`, ce qui réduit le rayon d'impact de chaque changement et découple les couches. — _preuves : `infra/envs/dev/app/backend.tf:5`, `infra/envs/dev/app/main.tf:11-27`, `infra/envs/dev/data/main.tf:21-39`, ADR-0027 `docs/adr/0027-terraform-modulaire-organise-en-couches-a-etats-separes.md:13`_
- **Versions maîtrisées.** Les racines déclarent `~> 6.69` et `>= 1.10.0, < 2.0.0`, les modules déclarent seulement un minimum (`>= 6.69`), ce qui est la convention HashiCorp. Les `.terraform.lock.hcl` sont commités avec des empreintes pour 3 plateformes. La CI fige Terraform 1.16.6 et Dependabot met à jour le fournisseur dans toutes les couches d'un coup. — _preuves : `infra/envs/dev/app/versions.tf:3-9`, `infra/modules/rag-api/versions.tf:1-10`, `infra/envs/dev/app/.terraform.lock.hcl:4-11`, `.github/workflows/pull-request.yml:20`, `.github/dependabot.yml:45-53`_
- **Modules sans connaissance de l'environnement ni du compte**, aux entrées strictement validées : image désignée par empreinte sha256 obligatoire, dimension d'index bornée, format de Function URL vérifié, plafond de concurrence ≥ 1. — _preuves : `infra/modules/rag-api/main.tf:1-2`, `infra/modules/rag-api/variables.tf:11-19`, `infra/modules/rag-api/variables.tf:49-58`, `infra/modules/vector-store/variables.tf:16-24`, `infra/modules/frontend/variables.tf:26-34`_
- **Aucun secret dans l'état.** Les clés LangFuse sont référencées par nom et par ARN seulement. L'adresse d'alerte vient de SSM et reste `sensitive`. `nonsensitive()` n'est appliqué, délibérément, qu'aux contrats non secrets. — _preuves : `infra/envs/dev/app/main.tf:36-43`, `infra/modules/observability/variables.tf:6-10`, `infra/envs/dev/observability/main.tf:29`, `infra/envs/dev/app/main.tf:22-27`_
- **Itération idiomatique.** `for_each` sur des cartes à clés stables (contrats, filtres de métriques, objets du site) ; `count` réservé aux bascules 0/1, lues avec `one()`. — _preuves : `infra/envs/dev/app/main.tf:99-107`, `infra/modules/observability/main.tf:60-73`, `infra/envs/dev/edge/main.tf:41-48`, `infra/envs/dev/edge/outputs.tf:18`_
- **`depends_on` explicite là où le fournisseur ne peut pas déduire l'ordre** (versionnage avant cycle de vie, blocage public avant politique, droits avant Lambda, filtres avant alarmes, politique avant action budgétaire). — _preuves : `infra/bootstrap/main.tf:72`, `infra/bootstrap/main.tf:100`, `infra/modules/rag-api/main.tf:129`, `infra/modules/observability/main.tf:113`, `infra/modules/budget-guard/main.tf:142`_
- **Chaîne de contrôle complète.** fmt, validate, tflint (preset `recommended` et ruleset AWS figé), terraform-docs et checkov tournent en pre-commit et en CI. Chaque PR reçoit un plan par couche avec un rôle OIDC en lecture seule. Le déploiement applique **le plan enregistré**. — _preuves : `.pre-commit-config.yaml:23-34`, `.tflint.hcl:2-15`, `.github/workflows/pull-request.yml:57`, `.github/workflows/pull-request.yml:67-93`, `scripts/apply-layer.sh:20`, `scripts/apply-layer.sh:37`_
- **Résultats d'outils propres.** `terraform fmt` : code de sortie 0. `terraform validate` : 14/14 « Success! ». tflint : 0 avertissement sur 14 répertoires. checkov : 251 contrôles réussis, 0 échec, 49 exceptions toutes motivées en ligne. — _preuves : `docs/audit/2026-10-21/contexte/terraform-fmt.txt`, `docs/audit/2026-10-21/contexte/tflint.txt`, `docs/audit/2026-10-21/contexte/checkov-summary.txt`, `docs/audit/2026-10-21/contexte/checkov-skipped.txt`_
- **Étiquettes et nommage cohérents.** `default_tags` dans les 7 blocs fournisseur, préfixe `${project}-${environment}` partout. — _preuves : `infra/envs/dev/app/providers.tf:4-12`, `infra/envs/dev/edge/providers.tf:16-29`, `infra/envs/dev/app/main.tf:7`_
- **Aucun identifiant long terme dans la configuration.** Profil SSO en local, OIDC en CI, rôles de plan et de déploiement séparés, rôle de plan privé des secrets SSM. — _preuves : `infra/bootstrap/providers.tf:1-2`, `infra/modules/github-oidc/main.tf:27-54`, `infra/modules/github-oidc/main.tf:70-86`_

## Faiblesses / constats

### [Medium] TF-F1 — Identité de l'environnement et clé d'état écrites en dur dans chaque couche dev : piège pour la copie vers prod
- **Preuves :**
  - `infra/envs/dev/app/backend.tf:4-5`, `infra/envs/dev/data/backend.tf:4-5`, `infra/envs/dev/edge/backend.tf:4-5` et `infra/envs/dev/observability/backend.tf:4-5` contiennent `bucket = "rag-tfstate-069295248429-eu-west-3"` et `key = "dev/<couche>/terraform.tfstate"` ;
  - `infra/envs/dev/app/variables.tf:7-11`, `infra/envs/dev/data/variables.tf:7-11`, `infra/envs/dev/edge/variables.tf:7-11` et `infra/envs/dev/observability/variables.tf:7-11` déclarent `environment` avec `default = "dev"`, sans validation.
- **Impact :** ADR-0028 annonce un « compte paramétré », mais pour créer `envs/prod/<couche>` il faudra corriger à la main au moins la clé d'état **et** la valeur d'`environment`, dans 4 dossiers. Si on oublie la clé, le plan prod tourne contre l'**état dev** : il proposerait de remplacer les ressources `rag-dev-*` par des `rag-prod-*`, et seul l'œil du relecteur de PR l'arrêterait. Si on oublie `environment`, la racine prod lit et écrit les contrats SSM `/rag/dev/*`. Les deux erreurs sont silencieuses jusqu'au plan.
- **Recommandation :**
  1. Passer en **configuration partielle du backend** : un bloc `backend "s3" {}` réduit à `use_lockfile` et `encrypt`, plus un `backend.hcl` par environnement, ou des arguments `-backend-config="key=<env>/<couche>/terraform.tfstate"` calculés depuis le chemin dans `scripts/apply-layer.sh` et le workflow de PR (https://developer.hashicorp.com/terraform/language/backend#partial-configuration).
  2. Supprimer le `default` d'`environment`, le fixer dans un `terraform.tfvars` par environnement et ajouter `validation { condition = contains(["dev","prod"], var.environment) }`.
  3. Option : un contrôle CI qui vérifie que le segment `envs/<env>` du chemin correspond à la clé d'état et à `environment`.
- **Solution alternative :** Terragrunt ou Terraform Stacks, qui génèrent backend et entrées à partir d'une seule déclaration par environnement. Pour : zéro copie de `backend.tf`, `providers.tf` et `versions.tf`. Contre : un outil ou un concept de plus à apprendre et à figer dans la CI, ce qui est disproportionné pour deux environnements. Les workspaces Terraform CLI sont déconseillés ici (un seul jeu de fichiers, risque d'appliquer dans le mauvais workspace). Effort : S pour la configuration partielle, M pour Terragrunt. Impact croisé : excellence opérationnelle +, fiabilité +.

### [Medium] TF-F2 — Bloc `import` conservé avec l'ARN dev en dur : il serait recopié dans prod
- **Preuves :** `infra/envs/dev/edge/imports.tf:4-7`, soit `to = aws_pricingplanmanager_subscription.cloudfront[0]` et `id = "arn:aws:pricingplanmanager::069295248429:subscription:sub_3KvQa8fmBfGoyoXJaftvm3ZMIWR"`.
- **Impact :** dans dev, ce bloc ne fait rien, puisque la ressource est déjà importée. Mais une copie de `edge/` vers `envs/prod/edge` ferait **importer l'abonnement dev dans l'état prod**. Deux états géreraient alors la même ressource, et l'apply prod réécrirait `resource_arns` vers la distribution et le WAF prod (`infra/envs/dev/edge/main.tf:47`), ce qui retirerait l'abonnement au forfait gratuit à dev (ADR-0051). C'est aussi un ARN de compte écrit en dur (voir TF-07).
- **Recommandation :** supprimer `imports.tf` (la doc HashiCorp indique qu'un bloc `import` peut être retiré une fois l'import fait : https://developer.hashicorp.com/terraform/language/import) et garder la trace dans ADR-0051 ou dans le README de la couche. Pour prod, faire de l'import une étape documentée et ponctuelle.
- **Solution alternative :** garder le bloc mais le rendre inopérant hors de dev, par exemple via un fichier `imports.tf` exclu du modèle de copie et une vérification CI qui refuse tout `import` contenant un autre compte ou un autre environnement. Pour : la trace reste dans le code. Contre : une règle de plus à maintenir pour une opération unique. Effort : S. Impact croisé : fiabilité +.

### [Medium] TF-F3 — Racines « épaisses » : valeurs invariantes et code standard à recopier pour prod
- **Preuves :**
  - configuration applicative en ligne : `infra/envs/dev/app/main.tf:69-85` (par exemple `RAG_MAX_OUTPUT_TOKENS = "800"`, `RAG_MAX_QUESTION_CHARS = "500"`, `RAG_MAX_GRAPH_STEPS = "10"`) ;
  - schéma d'index en ligne : `infra/envs/dev/data/main.tf:11-15` (`index_name`, `distance_metric`, `non_filterable_metadata_keys`, qui doivent correspondre au code d'ingestion) ;
  - `infra/envs/dev/edge/main.tf:36` (`price_class`) et `infra/envs/dev/edge/main.tf:32` (chemin relatif `../../../../web`) ;
  - fichiers standard identiques dans chaque couche : `providers.tf`, `versions.tf` et les variables `project`, `environment`, `region` (par exemple `infra/envs/dev/data/providers.tf:1-13`, `infra/envs/dev/data/versions.tf:1-11`, `infra/envs/dev/data/variables.tf:1-17`).
- **Impact :** avec la duplication décidée, environ 24 fichiers seront recopiés pour 4 couches. Les valeurs qui **doivent rester identiques** entre dev et prod (schéma de l'index S3 Vectors, bornes applicatives) existeront en deux exemplaires, et une correction faite d'un seul côté créera une dérive silencieuse. Exemple : une métadonnée non filtrable ajoutée dans dev mais pas dans prod casserait l'ingestion prod. Seules les valeurs qui diffèrent réellement d'un environnement à l'autre devraient vivre dans la racine.
- **Recommandation :** remonter les invariants dans les **valeurs par défaut des modules** (ou dans un module de composition par couche, par exemple `modules/app-layer`), et ne laisser dans `envs/<env>/<couche>` que `backend`, `terraform.tfvars` et l'appel du module avec les paramètres propres à l'environnement (`memory_size`, `reserved_concurrency`, `image_tag`, seuils). Factoriser les variables communes (project/environment/region, default_tags) au moyen d'un `common.auto.tfvars` partagé par environnement.
- **Solution alternative :** un module « environnement » unique par couche, appelé avec `environment = "dev"` ou `"prod"`. Pour : la racine prod tient en une vingtaine de lignes et la dérive devient impossible. Contre : une indirection de plus pour la lecture pédagogique. Effort : M. Impact croisé : maintenabilité +, modularité +.

### [Low] TF-F4 — Ressources de portée « compte » placées dans une couche d'environnement
- **Preuves :**
  - `infra/envs/dev/observability/main.tf:37-47` : le module `budget_guard` porte sur tout le compte, comme le dit le commentaire `infra/envs/dev/observability/main.tf:38-39` et ADR-0054 `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:41` ;
  - `infra/shared/main.tf:25` : `deploy_environments = ["dev"]`, écrit en dur dans la racine shared.
- **Impact :** recopier `observability` pour prod créerait un second budget couvrant tout le compte (alertes en double, deux coupe-circuits qui se déclenchent sur la même dépense), sans aucune erreur Terraform. Ouvrir le rôle de déploiement à prod demande en plus de modifier une valeur en ligne au lieu d'une variable.
- **Recommandation :** avant P7, créer une couche `infra/account` (ou étendre `shared`) qui porte `budget-guard` avec `protected_role_names` lus dans les contrats `/rag/<env>/api/role-name` des deux environnements, et faire de `deploy_environments` une variable de `shared`.
- **Solution alternative :** aucune meilleure. Le déplacement est déjà prévu (ADR-0054). Le constat sert à le rendre bloquant avant toute création de `envs/prod`.

### [Low] TF-F5 — `prevent_destroy` limité au bucket d'état ; ressources à données non protégées
- **Preuves :** `infra/bootstrap/main.tf:20-22` est le seul `prevent_destroy` du dépôt. Aucun `lifecycle` sur `infra/modules/vector-store/main.tf:14-26` (index S3 Vectors, recréé vide si `dimension` ou `distance_metric` change) ni sur `infra/modules/container-registry/main.tf:4-22` (dépôt ECR **partagé** entre dev et prod, qui porte les images de retour arrière).
- **Impact :** un remplacement de l'index rend l'API muette jusqu'à une nouvelle ingestion. C'est acceptable en dev, mais ce serait une indisponibilité en prod. Pour ECR, `force_delete = false` (`infra/modules/container-registry/variables.tf:38-42`) fait échouer la suppression si le dépôt contient des images, ce qui est un vrai garde-fou partiel. L'index, lui, n'en a aucun : `force_destroy = false` sur le bucket de vecteurs ne protège pas l'index, supprimé en premier.
- **Recommandation :** `prevent_destroy` n'accepte qu'une valeur littérale (https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle). Deux options : le fixer à `true` dans le module pour l'index et le dépôt ECR, en assumant la contrainte en dev ; ou ajouter en CI une vérification du plan JSON (`terraform show -json`) qui refuse toute action `delete` ou `replace` sur `aws_s3vectors_index` et `aws_ecr_repository` sans étiquette de PR explicite.
- **Solution alternative :** la vérification du plan en CI, avec jq ou conftest. Pour : elle s'applique selon l'environnement et couvre d'autres ressources. Contre : un script de plus. Effort : S.

### [Low] TF-F6 — Couplage implicite entre couches : délais (timeouts) et permission Lambda
- **Preuves :**
  - `infra/modules/frontend/main.tf:170` : `origin_read_timeout = 30` écrit en dur ;
  - `infra/modules/rag-api/variables.tf:38-47` : `timeout` vaut 30 par défaut et est validé jusqu'à 60 ;
  - `infra/modules/observability/variables.tf:22-26` : `function_timeout_seconds` vaut 30 par défaut et **n'est pas transmis** dans `infra/envs/dev/observability/main.tf:24-35` ;
  - `infra/modules/frontend/main.tf:219-235` : les permissions d'invocation de la fonction de la couche app sont créées dans la couche edge.
- **Impact :** si prod choisit `timeout = 45`, CloudFront coupe toujours à 30 s et l'alarme p95 garde un seuil faux. Si la fonction est renommée ou recréée dans `app`, ses permissions ne se reconstruisent qu'au prochain apply d'`edge`. Aucune de ces dépendances n'est vue par Terraform.
- **Recommandation :** publier `timeout` dans le contrat `/rag/<env>/api/*`, le consommer dans edge (nouvelle variable `origin_read_timeout`) et dans observability. Documenter dans le README d'app que tout changement de nom exige de réappliquer edge, déjà dans cet ordre dans `.github/workflows/deploy-dev.yml:101-108`.
- **Solution alternative :** aucune meilleure à cette échelle.

### [Low] TF-F7 — Partition « aws » écrite en dur dans les racines, alors que les modules utilisent `aws_partition`
- **Preuves :** `infra/shared/main.tf:16` ; `infra/envs/dev/app/main.tf:50`, `infra/envs/dev/app/main.tf:52` et `infra/envs/dev/app/main.tf:66` ; validation `startswith(p, "arn:aws:lambda:")` dans `infra/modules/container-registry/variables.tf:33`. À comparer avec `infra/modules/github-oidc/main.tf:6` et `infra/modules/budget-guard/main.tf:6`.
- **Impact :** il est faible, car le passage à une autre partition AWS est peu probable. Mais la convention est incohérente et les ARN se construisent à la main là où une source de données s'impose.
- **Recommandation :** `data "aws_partition"` et `data "aws_region"` dans les racines ; préférer les ARN publiés dans les contrats (par exemple un `role-arn`) aux ARN reconstruits.
- **Solution alternative :** aucune meilleure.

### [Low] TF-F8 — Couverture CI incomplète : bootstrap jamais planifié, pas de détection de dérive
- **Preuves :** `.github/workflows/pull-request.yml:70` (matrice sans `bootstrap`) ; `.github/workflows/deploy-dev.yml:5-6` (observability et shared appliqués à la main) ; aucun plan planifié dans `.github/workflows/`.
- **Impact :** une modification manuelle en console (dérive) sur `shared`, `observability` ou `bootstrap` reste invisible jusqu'à la prochaine PR qui touche ces couches, et indéfiniment pour `bootstrap`.
- **Recommandation :** ajouter `bootstrap` à la matrice de plan et un workflow `schedule` hebdomadaire qui exécute `plan -detailed-exitcode` sur toutes les couches avec le rôle de plan, puis ouvre une issue si le code de sortie vaut 2.
- **Solution alternative :** aucune meilleure.

### [Info] TF-F9 — Fichiers de verrouillage commités dans les modules
- **Preuves :** `infra/modules/rag-api/.terraform.lock.hcl` (et les 7 autres modules, d'après `git ls-files`).
- **Impact :** aucun sur le comportement, puisque Terraform ignore le verrou d'un module appelé. Mais ce sont des artefacts de `terraform_validate` qui laissent penser que les modules figent leur version, et ils multiplient les fichiers touchés par chaque PR Dependabot (`.github/dependabot.yml:46`).
- **Recommandation :** les ignorer (`infra/modules/**/.terraform.lock.hcl` dans `.gitignore`) et retirer `/infra/modules/*` des répertoires Dependabot Terraform, ou garder ce choix en le documentant.
- **Solution alternative :** aucune.

> Renvoi vers Sécurité (02) : `PowerUserAccess` sur le rôle de déploiement (`infra/modules/github-oidc/main.tf:122-125`) et l'état dev et prod dans un seul bucket accessible au même rôle de déploiement (isolation seulement logique, ADR-0028). Ces points relèvent de la largeur des droits ; ils ne sont pas notés ici (règle de dé-duplication).

## Grille des critères
| id | critère | verdict | preuves |
|----|---------|---------|---------|
| TF-01 | Organisation standard des modules (main/variables/outputs/providers), modules composables | Met | `infra/modules/*/{main,variables,outputs,versions}.tf` + README terraform-docs ; racines avec `backend.tf`, `providers.tf`, `versions.tf` (par exemple `infra/envs/dev/app/`) ; modules sans connaissance de l'environnement (`infra/modules/rag-api/main.tf:1-2`) |
| TF-02 | État distant verrouillé, jamais commité, segmenté | Met | `infra/bootstrap/backend.tf:4-10`, `infra/bootstrap/main.tf:20-101`, `.gitignore:25-29`, une clé par couche (`infra/envs/dev/*/backend.tf:5`) |
| TF-03 | Versions de Terraform et du fournisseur contraintes ; verrou commité | Met | `infra/envs/dev/app/versions.tf:3-9`, `infra/modules/rag-api/versions.tf:3-9`, `infra/envs/dev/app/.terraform.lock.hcl:4-11`, `.github/workflows/pull-request.yml:20`, `.tflint.hcl:11-15` |
| TF-04 | Variables typées, décrites, validées ; valeurs par défaut saines ; aucune inutilisée | Partial | 85/85 typées et décrites, 0 inutilisée (tflint preset recommended, `docs/audit/2026-10-21/contexte/tflint.txt`), validations riches dans les modules (`infra/modules/rag-api/variables.tf:11-58`). En revanche, `environment` vaut `"dev"` par défaut sans validation (`infra/envs/dev/*/variables.tf:7-11`), et `region`, `memory_size`, `log_retention_days`, `price_class` ne sont pas validées (`infra/modules/rag-api/variables.tf:32-36`, `infra/modules/rag-api/variables.tf:66-70`, `infra/modules/frontend/variables.tf:48-52`) |
| TF-05 | Sorties documentées ; secrets `sensitive` ; aucun secret dans l'état | Met | 50/50 sorties décrites ; `infra/modules/observability/variables.tf:9` ; LangFuse hors état (`infra/envs/dev/app/main.tf:36-43`) |
| TF-06 | `terraform fmt` propre et `terraform validate` réussi | Met | `docs/audit/2026-10-21/contexte/terraform-fmt.txt` (exit 0) ; `terraform validate` relancé : 14/14 « Success! » ; tflint 0 avertissement |
| TF-07 | Pas d'ID de compte, de région ni d'ARN en dur là où une variable ou une source de données convient | Partial | Compte lu par `aws_caller_identity` (`infra/shared/main.tf:4-8`), mais compte écrit en dur dans `infra/envs/dev/edge/imports.tf:6` et dans les 6 `backend.tf` (`infra/envs/dev/app/backend.tf:4`), et partition `arn:aws:` en dur (`infra/envs/dev/app/main.tf:50`). `us-east-1` est légitime pour CloudFront (`infra/envs/dev/edge/providers.tf:18`) |
| TF-08 | DRY via modules et `for_each` ; peu de copier-coller ; aucune ressource non gérée | Partial | 8 modules réutilisés, `for_each` sur les contrats (`infra/envs/dev/app/main.tf:99-107`). Mais les racines contiennent des invariants à recopier (`infra/envs/dev/app/main.tf:69-85`, `infra/envs/dev/data/main.tf:11-15`), du code standard ×6, et des ressources de portée compte dans la couche d'environnement (`infra/envs/dev/observability/main.tf:37-47`) |
| TF-09 | `count`/`for_each` bien employés ; pas d'adressage fragile par index | Met | `infra/envs/dev/edge/main.tf:42` (bascule 0/1) + `infra/envs/dev/edge/outputs.tf:18` (`one()`) ; `infra/modules/github-oidc/main.tf:71`, `infra/modules/github-oidc/main.tf:82` ; cartes à clés stables (`infra/modules/observability/main.tf:50-61`) |
| TF-10 | Dépendances explicites là où il faut ; pas de bug d'ordre caché | Partial | `depends_on` justes (`infra/bootstrap/main.tf:72`, `infra/modules/rag-api/main.tf:129`, `infra/modules/budget-guard/main.tf:142`) ; ordre des couches imposé en CI (`.github/workflows/deploy-dev.yml:101-108`). Mais couplages implicites entre couches (`infra/modules/frontend/main.tf:170`, `infra/modules/frontend/main.tf:219-235`, `infra/envs/dev/observability/main.tf:24-35`) |
| TF-11 | `lifecycle`/`prevent_destroy`/`ignore_changes` délibérés sur les ressources critiques ou à données | Partial | `prevent_destroy` sur le bucket d'état (`infra/bootstrap/main.tf:20-22`), `force_delete=false` et `force_destroy=false` par défaut (`infra/modules/container-registry/variables.tf:38-42`, `infra/modules/vector-store/variables.tf:43-47`) ; index S3 Vectors et ECR partagé sans `lifecycle` (`infra/modules/vector-store/main.tf:14-26`, `infra/modules/container-registry/main.tf:4-22`) |
| TF-12 | Étiquetage via `default_tags`/locals ; nommage cohérent | Met | `default_tags` dans les 7 blocs fournisseur (`infra/envs/dev/app/providers.tf:4-12`, `infra/envs/dev/edge/providers.tf:4-29`) ; préfixe `${project}-${environment}` (`infra/envs/dev/app/main.tf:7`) |
| TF-13 | Rôles assumés au moindre privilège ; aucun identifiant long terme dans la configuration | Met | `infra/bootstrap/providers.tf:1-2`, OIDC avec sujet immuable (`infra/modules/github-oidc/main.tf:13-17`, `infra/modules/github-oidc/main.tf:27-54`), plan sans accès aux secrets (`infra/modules/github-oidc/main.tf:70-86`). La largeur de `PowerUserAccess` est renvoyée à Sécurité (02) |
| TF-14 | Contrôles CI de l'IaC (fmt/validate/plan, tflint/checkov) | Met | `.pre-commit-config.yaml:23-34`, `.github/workflows/pull-request.yml:57`, `.github/workflows/pull-request.yml:67-93`, `scripts/apply-layer.sh:20-37` |

Calcul : (1,5 + 2,0 + 1,5 + 0,5 + 1,5 + 1,0 + 0,5 + 0,5 + 1,0 + 0,25 + 0,5 + 1,0 + 1,0 + 0,5) / 15,5 = 13,25 / 15,5 = **85,5**, arrondi à **85**.

## Améliorations priorisées
| priorité | action | effort |
|----------|--------|--------|
| P1 | Avant de créer `envs/prod` : configuration partielle du backend (clé calculée depuis le chemin dans `apply-layer.sh` et la CI), `environment` sans valeur par défaut et validé `dev`/`prod` (TF-F1) | S |
| P1 | Supprimer `infra/envs/dev/edge/imports.tf` et garder la trace dans ADR-0051 ou le README (TF-F2) | S |
| P1 | Sortir `budget-guard` dans une couche compte (`infra/account` ou `shared`) et rendre `deploy_environments` paramétrable (TF-F4) | M |
| P2 | Remonter les invariants (schéma d'index, bornes RAG_*) dans les valeurs par défaut des modules ou dans un module de composition par couche ; racines réduites aux seules différences entre environnements (TF-F3) | M |
| P2 | Protéger l'index S3 Vectors et le dépôt ECR partagé : `prevent_destroy` littéral ou vérification CI des `delete`/`replace` dans le plan JSON (TF-F5) | S |
| P2 | Plan hebdomadaire de détection de dérive sur toutes les couches, `bootstrap` compris (TF-F8) | S |
| P3 | Publier `timeout` dans le contrat de la couche app et le consommer dans edge et observability (TF-F6) | S |
| P3 | `aws_partition`/`aws_region` dans les racines ; validation d'`environment`, `region`, `memory_size`, `log_retention_days`, `price_class` (TF-F7, TF-04) | S |
| P3 | Ignorer les `.terraform.lock.hcl` des modules (TF-F9) | S |

## Notes et hypothèses
- **Couverture d'environ 95 %.** Tout le code Terraform a été lu et `validate` relancé. Aucun `plan` n'a pu être lancé (mode statique, live_aws désactivé) : la dérive réelle et le contenu de l'état distant ne sont donc pas vérifiés.
- Le nom du bucket dans les `backend.tf` est une contrainte de Terraform (aucune interpolation n'est possible dans un bloc backend). Le constat porte sur l'absence de configuration partielle, pas sur le littéral lui-même.
- L'état du bootstrap est stocké dans le bucket qu'il gère. Ce choix est documenté (`infra/bootstrap/backend.tf:1-2`) et acceptable : `prevent_destroy` et le versionnage couvrent le risque.
- `-lock=false` sur les plans de PR (`.github/workflows/pull-request.yml:85-89`) est cohérent avec un rôle en lecture seule et ne modifie pas l'état. Ce n'est pas un état partagé sans verrou.
- Les 49 exceptions checkov ont été recoupées avec le code. Elles sont motivées en ligne et relèvent du contenu sécurité, coût ou fiabilité (autres dimensions). Elles ne changent pas la note Terraform.
- La décision de dupliquer `envs/dev/*` vers `envs/prod/*` (un dossier par environnement) est un schéma reconnu par HashiCorp. Les constats TF-F1 à TF-F4 ne remettent pas en cause ce choix : ils portent sur ce qui le rend aujourd'hui risqué.
