# ADR-0057 — CI : workflow des pull requests (pre-commit et plan par couche)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0029, ADR-0056) | 2026-10-20 | Production (P6.2) |

## Contexte

Une pull request vers `develop` ou `main` doit être vérifiée avant toute revue humaine : mêmes contrôles qu'au poste (ADR-0029), et **plan Terraform** de chaque couche visible dans la PR. La CI s'authentifie par OIDC avec le rôle lecture seule `github-rag-ci-plan` (ADR-0056).

Les premières exécutions (PR #1) ont échoué sur cinq points, tous invisibles en local :

1. **OIDC refusé** (`Not authorized to perform sts:AssumeRoleWithWebIdentity`) : le dépôt utilise les **sujets immuables** de GitHub (`use_immutable_subject: true`). Le `sub` émis est `repo:FestiFete@1170742/RAG-LangChain@1425609029:pull_request`, et non `repo:FestiFete/RAG-LangChain:pull_request`.
2. **`terraform validate` « fichiers modifiés »** : les `.terraform.lock.hcl` ne contenaient que l'empreinte `darwin_arm64` ; `terraform init` sous Linux les complétait.
3. **checkov : 37 échecs** contre 0 en local, **à version égale (3.3.20)** : le paquet Homebrew n'exécute pas les contrôles de graphe (`CKV2_*` et une partie des `CKV_*` écrits en YAML), celui de PyPI si.
4. **Disque plein** (`no space left on device`) : `validate` initialise 14 répertoires, chacun avec sa copie du fournisseur AWS (775 Mo), soit ~11 Go.
5. **`ReadOnlyAccess` incomplet** : ni `s3vectors:ListTagsForResource` (couche data) ni `pricingplanmanager:GetSubscription` (couche edge). La politique gérée par AWS ne suit pas les services récents.

## Décision

Workflow `.github/workflows/pull-request.yml` :

- **job `controles`** : `pre-commit run --all-files`, avec les mêmes hooks qu'au poste (pytest, fmt, validate, tflint, checkov, terraform-docs, gitleaks, actionlint) et des outils aux **versions figées** (Terraform 1.16.6, tflint 0.64.0, terraform-docs 0.24.0, checkov 3.3.20, uv 0.13.0, pre-commit 4.7.0) ;
- **job `plan`** : matrice des 5 couches (`shared`, `envs/dev/{data,app,edge,observability}`), `fail-fast: false` ; `plan -lock=false` (le rôle ne peut pas écrire le verrou, et un plan ne modifie pas l'état) ; `-detailed-exitcode` (0 = rien, 2 = changements, 1 = erreur, seul cas d'échec) ;
- **un commentaire par couche**, retrouvé par un marqueur `<!-- plan:<couche> -->` et **mis à jour** à chaque commit (pas d'empilement) ;
- **actions figées par SHA de commit** (une étiquette `v4` peut être déplacée) ; `concurrency` annule l'exécution précédente de la même PR ;
- **sujet OIDC immuable** dans le module `github-oidc` : variable `github_repository_ids` (identifiants numériques du propriétaire et du dépôt) ;
- **cache partagé des fournisseurs** (`TF_PLUGIN_CACHE_DIR`) dans le job `controles` : une seule copie ;
- **politique `read-recent-services`** sur le rôle de plan : métadonnées S3 Vectors (actions explicites, **sans** `GetVectors`, `QueryVectors` ni `ListVectors`) et `pricingplanmanager:Get*`/`List*` ; noms d'actions vérifiés par IAM Access Analyzer (`validate-policy`) ;
- **fichiers de verrouillage multi-plateformes** : `terraform providers lock -platform=darwin_arm64 -platform=linux_amd64 -platform=linux_arm64` ;
- **checkov de PyPI au poste aussi** (`uv tool install checkov==3.3.20`) : poste et CI exécutent les mêmes contrôles ;
- les risques déjà acceptés en commentaire (journal §27, §37) deviennent des **exceptions `checkov:skip` motivées**, ainsi que les contrats SSM en `String` (sans secret, lisibles par le rôle de plan sans `kms:Decrypt`), le certificat CloudFront par défaut (ADR-0032), un faux positif Log4j (la règle est dans `modules/web-acl`) et la journalisation WAF (réexaminée en P7).

## Options écartées

| Option | Raison |
|---|---|
| Désactiver les sujets immuables du dépôt | Moins sûr : un dépôt renommé, ou supprimé puis recréé sous le même nom par un tiers, hériterait de la confiance |
| Joker `repo:FestiFete/*` ou `StringLike` | Élargit la confiance sans nécessité |
| Contrôles réécrits dans le workflow (sans pre-commit) | Deux définitions des mêmes contrôles, qui finissent par diverger |
| Plan avec verrou (`-lock=true`) | Exigerait l'écriture dans le bucket d'état pour le rôle des PR |
| Plan publié comme artefact seulement | Moins lisible en revue ; le commentaire est le livrable attendu (critère de fin de P6) |
| `s3vectors:Get*` / `List*` pour le rôle de plan | Inclurait `GetVectors` et `ListVectors` : lecture du contenu indexé, inutile pour un plan |
| Garder checkov de Homebrew en local | Contrôle plus faible au poste, sans aucun signal : c'est ce qui a masqué 37 constats |
| `skip-check` global dans un fichier `.checkov.yaml` | Une exception doit être lisible **à côté de la ressource**, avec sa raison |

## Conséquences

- + Une PR montre ses contrôles et le plan de chaque couche, sans clé AWS
- + Poste et CI exécutent exactement les mêmes contrôles, aux mêmes versions
- + La confiance OIDC suit l'**identité** du dépôt, pas son nom
- - Chaque nouveau service AWS utilisé peut demander une lecture explicite pour le rôle de plan (ReadOnlyAccess en retard)
- - 49 exceptions checkov, toutes motivées dans le code ; à relire à l'audit (P7)
- - ~6 min de CI par PR (dont ~3 min de `terraform init` dans `validate`), sur 2 000 min gratuites par mois (dépôt privé)
- - Le plan de `envs/dev/observability` affiche un changement tant que le budget reste à 0,01 $ (test du coupe-circuit en cours)

## Références

- APPRENTISSAGE.md §46 ; [Sujets OIDC immuables](https://docs.github.com/actions/reference/security/oidc) ; [`terraform providers lock`](https://developer.hashicorp.com/terraform/cli/commands/providers/lock) ; PR #1
