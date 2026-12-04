# Sécurité — Audit

**Score :** 74/100  **Maturité :** 3 (Defined)  **Couverture :** 85 %  **Confiance :** medium
**Applicable :** oui

**Score précédent (2026-10-23) :** 71/100 → **actuel :** 74/100

> Lecture du chiffre : SEC-12 passe de Partial à Met, parce que le contenu des traces de dev est désormais gardé 7 jours et que la page le dit (SEC-F13 corrigé). SEC-02 reste Met et se renforce : plus aucun secret en SSM, LangFuse est retiré (SEC-F10 corrigé). Les autres critères gardent leur verdict. Deux constats nouveaux pèsent sur SEC-14 et SEC-01 sans changer leur verdict (Partial). Le premier, vérifié dans GitHub, montre qu'aucune branche n'est protégée et que l'environnement `prod` n'a pas d'approbateur (SEC-F15). Le second est une voie de contournement du correctif SEC-F12 (suppression puis recréation d'un rôle).

## Charte et périmètre
Ce pilier évalue la confidentialité, l'intégrité et la disponibilité :
- identités et accès : rôles d'exécution, limite de permissions, OIDC de la CI, réglages GitHub qui la conditionnent ;
- politiques de ressource du Runtime et de la Gateway, et Cedar ;
- coupe-circuit, vu sous l'angle des droits ;
- filtre d'attaques de prompt et jeu adversarial ;
- protection des données au repos et en transit, exposition réseau, secrets ;
- détection : CloudTrail et le reste ;
- chaîne de livraison ;
- sécurité applicative : BFF, agent, outils, page web, mémoire des visiteurs ;
- hook de garde des agents de code.

Hors périmètre : sauvegarde et reprise (voir **Reliability, 03**) ; hygiène IaC (voir **Terraform, 08**) ; laboratoire V1-V4.

Mode **statique + AWS en lecture seule**, au commit `3e78d33d5f74` (`develop` + documentation E3).
- AWS : on s'appuie sur l'instantané du 2026-12-02 (`docs/audit/2026-12-02/contexte/aws/`). La session SSO `rag-dev` a **expiré** pendant l'audit (« Token has expired and refresh failed » sur `iam get-role`). Aucune lecture AWS complémentaire n'a donc pu être faite : les limites de permissions réelles des rôles, GuardDuty et Access Analyzer au niveau du compte n'ont pas été vérifiés en direct.
- GitHub : les réglages ont été lus en lecture seule (`gh api`, `gh repo view`) : visibilité, environnements, protections de branches, sujet OIDC, variables.

Contexte respecté, non compté comme oubli :
- démo publique, compte unique, 20 $/mois, un seul mainteneur ;
- eu-west-3 seule ;
- filtre d'attaques en **détection**, par décision mesurée (ADR-0096) ;
- second appelant du Runtime en dev seulement (ADR-0098) ;
- test d'intrusion hors périmètre (Q7).

Ancrage documentaire (serveur MCP de documentation AWS disponible cette fois) :
- SEC03-BP02 Grant least privilege access : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- SEC01-BP01 Separate workloads using accounts : https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html
- SEC04-BP01 Configure service and application logging : https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_detect_investigate_events_app_service_logging.html
- SEC06-BP06 Validate software integrity : https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sec_protect_compute_validate_software_integrity.html
- Clés de condition d'IAM. `iam:DeleteRole` accepte `iam:PermissionsBoundary`, ce qui fonde le résidu de SEC-F12 : https://docs.aws.amazon.com/service-authorization/latest/reference/list_iam.html
- Politique TLS du certificat CloudFront par défaut : https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html

## Différentiel avec le 2026-10-23

| id | sévérité (avant → maintenant) | titre | statut | preuve actuelle |
|----|-------------------------------|-------|--------|-----------------|
| SEC-F1 | Medium → Medium | Le rôle de déploiement garde PowerUserAccess | Partiellement corrigé (inchangé depuis le 2026-10-23) | `infra/modules/github-oidc/main.tf:175-178` (PowerUserAccess). Aucun refus sur Bedrock, la mémoire, les journaux de contenu ni la piste dans `:272-312`. Le rôle sert désormais à **chaque push** sur `develop` (variable `DEV_DEPLOY_ENABLED=true`, lue par `gh api`) |
| SEC-F2 | Low → Low | L'évaluation tourne avec le rôle de déploiement et installe le laboratoire | Toujours ouvert, **réactivé** et étendu à la prod | `.github/workflows/deploy-dev.yml:186-189` et `.github/workflows/deploy-prod.yml:44-50` (`github-rag-ci-deploy` puis `uv sync --frozen`) ; `pyproject.toml:43` (`default-groups = ["dev", "local", "lab", "runtime"]`) |
| SEC-F3 | Medium → Medium | Détection incomplète | Toujours ouvert (partiel) | Aucune ressource `aws_guardduty_*`, `aws_accessanalyzer_*`, `aws_securityhub_*`, `aws_config_*` ni `aws_cloudwatch_event_rule` dans `infra/` (recherche sur tous les `*.tf`). Piste sans CloudWatch Logs (`infra/account/main.tf:412`), bucket `force_destroy = true` (`:260`) |
| SEC-F4 | Medium → Medium | Un seul rôle de déploiement pour dev et prod, dans un même compte | Toujours ouvert, et la prod est désormais en service | `infra/shared/main.tf:164` ; `infra/modules/github-oidc/main.tf:30` ; `.github/workflows/deploy-dev.yml:89`, `deploy-prod.yml:44` ; seule barrière GitHub : une politique de branche (SEC-F15) |
| SEC-F5 | Medium → Medium | Un seul visiteur peut saturer l'API | Partiellement corrigé | Prod à 2 exécutions (`infra/envs/prod/bff/terraform.tfvars:5`), dev à 1 (`infra/envs/dev/bff/terraform.tfvars:6`) ; nouvel essai progressif sur 429 (`web/app.js:95-113`) ; WAF inchangé, 30 requêtes par IP sur 5 min (`infra/layers/edge/variables.tf:18-22`) |
| SEC-F6 | Low → Low | Politique TLSv1 côté visiteurs | Toujours ouvert | `infra/modules/frontend/main.tf:205-207` ; constaté en direct : `"tls": "TLSv1"` sur les deux distributions (`contexte/aws/cloudfront.json`) |
| SEC-F7 | Low → Low | ReadOnlyAccess du rôle de plan | Toujours ouvert (partiel) | `infra/modules/github-oidc/main.tf:64-67` ; refus du contenu `:91-132` ; voir SEC-F11 pour la publication des plans |
| SEC-F8 | Low → Low | Intégrité de la chaîne de livraison incomplète | Toujours ouvert | `.github/workflows/deploy-dev.yml:107`, `scripts/push-image.sh:30` (`--provenance=false --sbom=false`) ; `.github/workflows/pull-request.yml:43-44` (terraform-docs sans empreinte) |
| SEC-F9 | Low → Low | Résultats de l'analyse ECR non exploités | Toujours ouvert | Analyse à l'envoi active (`contexte/aws/ecr.json`), aucune règle EventBridge dans `infra/` |
| SEC-F10 | Low → — | Clés LangFuse sous `aws/ssm` | **Corrigé** | `infra/shared/main.tf:165` (`protected_parameter_paths = []`, « plus aucun secret en SSM ») ; la limite n'a plus de droit SSM (`infra/shared/main.tf:33-157`) ; aucun paramètre `langfuse` parmi les 79 de `contexte/aws/ssm-parametres.json` |
| SEC-F11 | Info → Low | Visibilité du dépôt | Statut tranché : le dépôt est **public**. Le constat devient : plans publiés en entier | `gh repo view` : `"visibility":"PUBLIC"` ; `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:9` dit encore « privé » ; `.github/workflows/pull-request.yml:104`, `:122`, `:130` |
| SEC-F12 | Medium → Medium | Motif de la limite plus large que le coupe-circuit ; confiance réécrivable | **Partiellement corrigé** : noms exacts et `UpdateAssumeRolePolicy` retiré, mais il reste la voie suppression puis recréation | `infra/shared/main.tf:8-16`, `:85-89` ; `infra/modules/github-oidc/main.tf:204-206` ; `scripts/simulate_iam.py:85`, `:104-105`. Résidu : `infra/modules/github-oidc/main.tf:228-241` |
| SEC-F13 | Medium → — | Contenu des conversations gardé 14 jours en dev, contre l'avis de la page | **Corrigé** | `infra/layers/agent/main.tf:117-118` (7 jours si contenu) ; en direct, journaux du Runtime dev à 7 j et `aws/spans` à 7 j (`contexte/aws/journaux.json`) ; avis complété `web/index.html:61` ; ADR-0090 |
| SEC-F14 | Info → Info | La session (`x-session-id`) est la seule clé de la conversation | Toujours ouvert (inchangé, risque accepté) | `src/rag_bff/handler.py:37`, `:99-102`, `:114-119` |
| SEC-F15 | Medium (nouveau) | Branches `develop` et `main` non protégées, environnement `prod` sans approbateur | Nouveau | `gh api …/branches/{develop,main}/protection` : « Branch not protected » (404) ; aucun ruleset ; environnements `dev` et `prod` réduits à une politique de branche, `can_admins_bypass: true` |
| SEC-F16 | Low (nouveau) | Le hook de garde ne couvre ni le déclenchement de la prod, ni les verbes qui touchent l'IAM, la piste ou les budgets | Nouveau | `.claude/hooks/guard_bash.py:21-34` ; essai sur le hook : aucune demande de confirmation pour `gh workflow run deploy-prod.yml --ref main`, `git push origin develop:main`, `aws cloudtrail stop-logging`, `aws iam attach-role-policy` |

Bilan : 2 corrigés (SEC-F10, SEC-F13), 3 partiellement corrigés (SEC-F1 inchangé, SEC-F5, SEC-F12), 9 toujours ouverts (SEC-F2, SEC-F3, SEC-F4, SEC-F6, SEC-F7, SEC-F8, SEC-F9, SEC-F11, SEC-F14), 0 sans objet ; 2 nouveaux constats (SEC-F15, SEC-F16).

## Ce que la reconstruction apporte à ce pilier
- **Coupe-circuit fermé par noms exacts.**
  - La limite n'autorise Bedrock qu'aux rôles `rag-<env>-runtime` et `rag-<env>-tools` (`infra/shared/main.tf:11`, `:76-90`).
  - Elle autorise `ApplyGuardrail` au seul BFF (`:95-108`).
  - La CI ne gère que la liste exacte (`:14-16`, `:171`).
  - Le simulateur vérifie `rag-x-runtime` refusé des deux côtés (`scripts/simulate_iam.py:85`, `:105`), et le coupe-circuit attaché coupe aussi le Runtime et le filtre (`:92-94`). Résultat : 36/36 selon `docs/exploitation.md:83`.
- **Plus aucun secret dans le compte** pour la production : LangFuse est retiré (ADR-0089), et l'ancien module `rag-api` est supprimé.
- **Filtre d'attaques de prompt** (ADR-0096) :
  - Bedrock Guardrails `PROMPT_ATTACK`, appliqué par le BFF à la question seule, sur une version publiée et figée (`infra/modules/prompt-guardrail/main.tf:58-66`) ;
  - le verdict est journalisé, jamais la question (`src/rag_bff/guardrail.py:37-46`) ;
  - message neutre en cas de blocage (`src/rag_bff/handler.py:40`) ;
  - mode détection motivé par un faux positif mesuré (`docs/adr/0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md:66-68`) ;
  - panne du filtre = passage, assumé (`src/rag_bff/guardrail.py:12-14`, `:81-84`).
- **Jeu adversarial déterministe** de 37 cas (29 attaques, 8 témoins : `adversarial_questions.json`, `scripts/evaluate_adversarial.py:1-20`). Il bloque la bascule de `live` en dev (`.github/workflows/deploy-dev.yml:197-221`) et commande le retour arrière en prod (`.github/workflows/deploy-prod.yml:139-152`). Une red team promptfoo est menée hors CI, sans génération distante (`docs/adr/0096-…md:89-94`).
- **CVE acceptée retirée** : pip-audit `--strict` tourne sans aucune exception (`.pre-commit-config.yaml:76-82`) ; constat du 2026-12-02 : « No known vulnerabilities found » (`contexte/pip-audit-prod.txt`).
- **Hook de garde des agents de code** (ADR-0097) : demande de confirmation sur destruction, état Terraform et apply hors dev (`.claude/hooks/guard_bash.py:21-60`). C'est utile, mais incomplet (SEC-F16).
- **Point de vigilance.** La prod est en service avec le même rôle de déploiement que la dev (SEC-F4), et ce rôle est aussi appelant du Runtime de dev (`infra/envs/dev/agent/terraform.tfvars:12`). Les protections GitHub, présentées le 2026-10-23 comme l'atténuation principale, sont minimales (SEC-F15).

## Points forts
- **Politiques de ressource « Deny sauf `aws:PrincipalArn` »** sur le Runtime et la Gateway : seul l'appelant prévu passe, administrateur compris. _Preuve : `infra/modules/agent-runtime/main.tf:192-217`, `infra/modules/agentcore-gateway/main.tf:134-161`, `infra/layers/agent/main.tf:122-123`._
- **Cedar en ENFORCE**, refus par défaut, liste blanche d'appelants et d'articles existants. _Preuve : `infra/modules/agentcore-gateway/main.tf:118-126`, `infra/layers/gateway/variables.tf:24-26`, `infra/layers/gateway/policies/get_article.cedar.tftpl`, `search_constitution.cedar.tftpl`._
- **Rôles d'exécution au plus juste et protégés contre le confused deputy.** Exemple, le BFF : ses journaux, `InvokeAgentRuntime` sur `live` seulement, CE guardrail. Tous les rôles portent la limite. _Preuve : `infra/modules/bff/main.tf:37-99`, `infra/modules/agent-runtime/main.tf:31-49`, `infra/modules/agentcore-gateway/main.tf:28-47`, `infra/modules/rag-tools/main.tf:46-56`._
- **Limite de permissions resserrée** : noms exacts pour Bedrock et le filtre, rien d'autre que les besoins des composants. _Preuve : `infra/shared/main.tf:33-157`._
- **Élévation de privilèges par la CI largement fermée.** La limite est obligatoire, l'attache réservée aux politiques `rag-*`, et `UpdateAssumeRolePolicy` est retiré. La CI ne peut ni retirer la limite, ni détacher ou réécrire le coupe-circuit, ni toucher aux budgets. _Preuve : `infra/modules/github-oidc/main.tf:199-313`, `scripts/simulate_iam.py:95-108`._
- **OIDC à sujet immuable**, vérifié dans GitHub (`use_immutable_subject: true`) ; permissions par défaut des workflows en lecture ; approbation exigée pour les workflows de tous les contributeurs externes. _Preuve : `infra/modules/github-oidc/main.tf:13-54`, `gh api …/actions/oidc/customization/sub`, `…/actions/permissions/workflow`, `…/fork-pr-contributor-approval`._
- **Le rôle de plan ne lit pas les conversations** (journaux AgentCore, `aws/spans`, mémoire, X-Ray, piste). _Preuve : `infra/modules/github-oidc/main.tf:88-139`, `infra/shared/main.tf:166-168`, `scripts/simulate_iam.py:110-119`._
- **Minimisation des données des visiteurs** :
  - contenu des traces masqué en prod ;
  - 7 jours en dev, annoncés sur la page ;
  - mémoire courte et effaçable ;
  - piste sans le chemin normal.

  _Preuve : `infra/layers/agent/main.tf:73-99`, `:117-118`, `infra/envs/prod/agent/terraform.tfvars:9`, `web/index.html:39`, `:60-61`, `infra/account/main.tf:242-255`, `contexte/aws/journaux.json`._
- **Journaux sans contenu** (BFF, Runtime, outils) : longueurs, codes, durées, noms d'outils ; pas de trace de pile dans les journaux JSON du Runtime. _Preuve : `src/rag_bff/handler.py:180-182`, `src/rag_app/service.py:58-64`, `:108-111`, `src/rag_tools/handler.py:63-72`._
- **Validation des entrées en couches.** BFF : corps ≤ 4 Kio, JSON, session par expression régulière. Puis filtre, agent (≤ 500 caractères, 10 étapes), outils, Cedar. Front sans `innerHTML` (DOM et `textContent`), CSP stricte. _Preuve : `src/rag_bff/handler.py:34-37`, `:81-102`, `infra/layers/agent/main.tf:135-139`, `web/app.js:39-82`, `web/index.html:8`._
- **Façade privée** :
  - OAC SigV4 vers S3 et vers la Function URL `AWS_IAM` ;
  - permission limitée à CETTE distribution et à l'appel par l'URL ;
  - blocage d'accès public complet sur les 4 buckets (constaté en direct).

  _Preuve : `infra/modules/bff/main.tf:169-174`, `infra/modules/frontend/main.tf:219-237`, `contexte/aws/s3.txt`._
- **Piste CloudTrail** multirégion, fichiers signés, HTTPS seulement, événements de données d'AgentCore hors chemin normal. _Preuve : `infra/account/main.tf:258-413`, `contexte/aws/cloudtrail.json` (multi : true, validation : true)._
- **Image du Runtime durcie** : bases figées par empreinte, groupe `runtime` seul, utilisateur numérique non root, déploiement par empreinte, étiquettes immuables, analyse à l'envoi. _Preuve : `Dockerfile.runtime:11`, `:14`, `:25`, `:32`, `:43`, `infra/layers/agent/main.tf:42-45`, `:109`, `contexte/aws/ecr.json`._
- **Chaîne d'outils** : actions figées par SHA, gitleaks, detect-private-key, checkov 470 réussis / 0 échec, tflint 0 alerte. _Preuve : `.github/workflows/pull-request.yml:30-39`, `.pre-commit-config.yaml:15-21`, `contexte/checkov-summary.txt`, `contexte/tflint.txt`._

## Faiblesses / constats

### [MEDIUM] SEC-F15 — Branches `develop` et `main` non protégées, environnement `prod` sans approbateur : rien n'impose une PR ni des contrôles avant un déploiement (nouveau)
- **Preuve :**
  - `gh api repos/<dépôt>/branches/develop/protection` et `…/main/protection` : « Branch not protected » (HTTP 404) ; `gh api …/rulesets` : vide.
  - `gh api …/environments` : `dev` et `prod` n'ont qu'une règle `branch_policy` (`develop`, `main`), aucun approbateur, `can_admins_bypass: true`.
  - `deploy-dev` se lance à chaque push sur `develop` (`.github/workflows/deploy-dev.yml:18-22`, variable `DEV_DEPLOY_ENABLED=true`).
  - `deploy-prod` est manuel, « le clic EST l'approbation » (`.github/workflows/deploy-prod.yml:1-2`, `:17-18`).
  - `CLAUDE.md:55` autorise l'agent de code à fusionner ses PR quand la CI est verte.
  - Critère : SEC06-BP06, https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/sec_protect_compute_validate_software_integrity.html
- **Impact :**
  - Un push direct sur `develop` contourne les contrôles de PR (pre-commit, gitleaks, checkov, plan) et part aussitôt dans AWS sous `github-rag-ci-deploy`, qui a PowerUserAccess et pilote aussi la prod (SEC-F1, SEC-F4). Ce push peut venir du mainteneur, d'une session d'agent ou d'un jeton volé.
  - Le « vert de la CI » dont dépend l'autonomie de l'agent n'est pas imposé par GitHub.
  - Rien ne s'interpose entre l'écriture sur `main` et un déploiement en prod.
  - Le 2026-10-23, ces protections étaient comptées comme l'atténuation principale de SEC-F1 et SEC-F4 (« non vérifiables ») ; elles sont vérifiées ici et absentes.
  - Gravité tempérée : un seul collaborateur (admin), approbation exigée pour les workflows des contributeurs externes.
- **Recommandation :**
  - Un ruleset sur `develop` et `main` : PR obligatoire, contrôles `controles` et `plan` requis, pas de push forcé ni de suppression, historique linéaire au choix. L'administrateur ne doit pas pouvoir contourner sans trace (liste de contournement vide, ou réservée à une procédure documentée).
  - Environnement `prod` : un approbateur obligatoire (le mainteneur), `can_admins_bypass: false` et, au choix, un délai d'attente.
  - Codifier ces réglages (provider Terraform `github`, ou script `gh api` versionné) pour qu'ils soient revus comme le reste.
- **Solution alternative :** GitHub Merge Queue avec les contrôles requis. Elle donne le même résultat et garde la fusion automatique de l'agent sur une base vérifiée.
  - Avantages : aucun push direct possible, fusion automatique conservée.
  - Inconvénients : un peu plus lent, réglage supplémentaire.
  - Effort S. Impact : operational-excellence +, maintainability +.

### [MEDIUM] SEC-F1 — Le rôle de déploiement garde PowerUserAccess, et il sert maintenant à chaque push (partiellement corrigé, inchangé)
- **Preuve :** `infra/modules/github-oidc/main.tf:175-178`. Aucun refus sur `bedrock:InvokeModel`, `bedrock-agentcore:ListEvents`/`GetEvent`, `logs:GetLogEvents`/`FilterLogEvents`/`StartQuery`, `cloudtrail:StopLogging`/`DeleteTrail`/`PutEventSelectors` ni `s3:DeleteObject` sur `rag-cloudtrail-*` (`:272-312`). Le coupe-circuit ne vise que les rôles des contrats (`infra/account/main.tf:11-30`). Usage : `.github/workflows/deploy-dev.yml:89`, `:123`, `:186`, `:233` ; `deploy-prod.yml:44`. Critère : SEC03-BP02, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_permissions_least_privileges.html
- **Impact :** un job compromis peut :
  - lire 7 jours de conversations (mémoire de dev et de prod) et 7 jours de traces avec contenu en dev ;
  - dépenser du Bedrock sous une identité que le coupe-circuit ne voit pas ;
  - arrêter la piste sans alerte (SEC-F3).

  En octobre, le workflow était suspendu. Il tourne désormais à chaque fusion, et les dépendances du laboratoire s'installent sous ce rôle (SEC-F2).
- **Recommandation :** ajouter à `deploy_iam` des refus explicites :
  - `bedrock:Invoke*`, `bedrock:Converse*` ;
  - `bedrock-agentcore:ListEvents`, `GetEvent`, `*MemoryRecord*` ;
  - `logs:GetLogEvents`, `FilterLogEvents`, `StartQuery` sur `/aws/bedrock-agentcore/*` et `aws/spans*` ;
  - `cloudtrail:StopLogging`, `DeleteTrail`, `UpdateTrail`, `PutEventSelectors` ;
  - `s3:DeleteObject*` et `s3:PutLifecycleConfiguration` sur `rag-cloudtrail-*`.

  Ajouter les cas au simulateur. Attention : `evaluate_agentcore.py` lit les traces de dev. Il faut lui donner un rôle d'évaluation dédié (voir SEC-F2) avant de refuser ces lectures au déployeur. Ensuite, remplacer PowerUserAccess par une politique par service limitée aux ressources `rag-*`.
- **Solution alternative :** rôles par couche (data, tools, gateway, agent, bff, edge, observability) et par environnement, l'IAM restant à l'administrateur.
  - Avantages : rayon d'impact minimal, aucune voie vers la détection ni vers les données des visiteurs.
  - Inconvénients : plus de rôles, une étape manuelle pour l'IAM.
  - Effort M. Impact : operational-excellence −, terraform ±.

### [MEDIUM] SEC-F12 — Noms exacts et confiance figée : corrigé ; mais la CI peut supprimer puis recréer un rôle protégé avec une confiance libre (partiellement corrigé)
- **Preuve :**
  - Corrigé : noms exacts dans la limite et dans la CI (`infra/shared/main.tf:8-16`, `:85-89`) ; `iam:UpdateAssumeRolePolicy` retiré (`infra/modules/github-oidc/main.tf:204-206`) ; contrôles `scripts/simulate_iam.py:85`, `:104-105` ; ADR-0090.
  - Résidu : `ChangeProjectRolesOnlyWithinBoundary` autorise `iam:DeleteRole` **et** `iam:CreateRole` sur les rôles gérés, sous la seule condition `iam:PermissionsBoundary` (`infra/modules/github-oidc/main.tf:228-241`). D'après la référence d'autorisation d'IAM, `DeleteRole` accepte bien cette clé (https://docs.aws.amazon.com/service-authorization/latest/reference/list_iam.html).
  - Aucune condition ne porte sur la politique de confiance passée à `CreateRole`. Les politiques gérées du projet se détachent (`:245-261`), et le coupe-circuit n'est pas attaché en temps normal.
  - Le simulateur ne teste que `UpdateAssumeRolePolicy`, pas `DeleteRole` + `CreateRole`.
- **Impact :** un job de déploiement compromis peut supprimer `rag-prod-runtime` (ou `rag-dev-runtime`), puis le recréer sous le même nom et avec la limite, mais avec une confiance vers un compte externe. On obtient la même porte dérobée durable que celle que le correctif voulait fermer. Elle est plafonnée par la limite, mais ce plafond comprend Bedrock (le nom est dans la liste), la lecture de la mémoire des visiteurs et l'appel de la Gateway, que sa politique de ressource accepte pour ce nom. Sans Access Analyzer (SEC-F3), rien ne le signale. Une session `environment:dev` suffit, puisque le rôle est commun (SEC-F4).
- **Recommandation :**
  - Retirer `iam:DeleteRole` et `iam:CreateRole` du déployeur : les rôles sont stables, leur création et leur suppression peuvent rester à l'administrateur, comme les confiances (ADR-0090).
  - À défaut, ajouter un refus de `iam:CreateRole` quand la confiance ne vise pas un principal de service attendu. L'IAM n'offre pas de clé de condition sur le contenu de la confiance : seule la première option est sûre.
  - Ajouter le cas `DeleteRole` au simulateur.
- **Solution alternative :** Access Analyzer (accès externe) avec une règle EventBridge sur ses constats et sur `CreateRole` vers SNS. Il détecte au lieu d'empêcher, et vaut aussi pour SEC-F3.
  - Avantages : gratuit, couvre aussi les politiques de ressource.
  - Inconvénients : réaction après coup.
  - Effort S. Impact : operational-excellence +.

### [MEDIUM] SEC-F3 — Détection incomplète : piste présente, mais ni GuardDuty, ni Access Analyzer, ni alerte, et piste neutralisable (toujours ouvert)
- **Preuve :** aucune ressource `aws_guardduty_*`, `aws_accessanalyzer_*`, `aws_securityhub_*`, `aws_config_*` ni `aws_cloudwatch_event_rule` dans `infra/` (recherche sur tous les `*.tf`, hors `.terraform`). Piste sans envoi vers CloudWatch Logs (`infra/account/main.tf:412`, exception checkov motivée par le coût). Bucket sans versionnage, `force_destroy = true` (`:260`, `:263`, constaté : `versionnage=None` dans `contexte/aws/s3.txt`). Non vérifié au niveau du compte en direct (session SSO expirée). Critère : SEC04-BP01, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec_detect_investigate_events_app_service_logging.html
- **Impact :** inchangé. Les appels inattendus sont gardés 90 jours, mais personne n'est prévenu d'une confiance externe (SEC-F12), d'identifiants compromis ou de l'arrêt de la piste. Les 28 alarmes en place (`contexte/aws/alarmes.json`) portent sur le service et le coût, pas sur la sécurité.
- **Recommandation :**
  - IAM Access Analyzer (accès externe, gratuit).
  - Une règle EventBridge sur `StopLogging`, `DeleteTrail`, `UpdateTrail`, `PutEventSelectors`, `CreateRole`, `DeleteRole`, `PutRolePolicy` et `AttachRolePolicy` vers le sujet SNS du compte.
  - GuardDuty, avec les constats de sévérité ≥ 7 vers SNS.
- **Solution alternative :** au minimum, Access Analyzer et une règle sur `StopLogging`/`DeleteTrail`.
  - Avantages : coût nul.
  - Inconvénients : pas de détection comportementale.
  - Effort S. Impact : cost − (GuardDuty, quelques $/mois), operational-excellence +.

### [MEDIUM] SEC-F4 — Un seul rôle de déploiement pour dev et prod, dans un même compte, alors que la prod est en service (toujours ouvert)
- **Preuve :** `infra/shared/main.tf:164` (`deploy_environments = ["dev", "prod"]`) ; `infra/modules/github-oidc/main.tf:30` (une confiance pour les deux sujets) ; `.github/workflows/deploy-dev.yml:89` et `deploy-prod.yml:44` (même rôle) ; ce même rôle est appelant du Runtime de dev (`infra/envs/dev/agent/terraform.tfvars:12`). Seule barrière côté GitHub : la politique de branche des environnements (SEC-F15). Critère : SEC01-BP01, https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_securely_operate_multi_accounts.html
- **Impact :** un job de dev, lancé à chaque push sur `develop` sans approbation, a exactement les droits de la prod, qui sert désormais des visiteurs (`rag_prod_agent` READY, `contexte/aws/agentcore-runtimes.json`).
- **Recommandation :** un rôle par environnement (confiance `environment:dev` ou `environment:prod` seulement), avec des listes `managed_role_name_patterns` et des ressources limitées à `rag-<env>-*` ; à terme, un compte dédié à la prod.
- **Solution alternative :** compte séparé pour la prod (Organizations, SCP).
  - Avantages : vraie frontière ; les SCP fermeraient aussi SEC-F12.
  - Inconvénients : gestion d'Organizations.
  - Effort M. Impact : cost ±, operational-excellence −.

### [MEDIUM] SEC-F5 — L'API publique reste saturable par un ou deux visiteurs (partiellement corrigé)
- **Preuve :** prod à 2 exécutions (`infra/envs/prod/bff/terraform.tfvars:5`), dev à 1 (`infra/envs/dev/bff/terraform.tfvars:6`) ; limite WAF de 30 requêtes par IP sur 5 minutes, tous chemins (`infra/layers/edge/variables.tf:18-22`, `infra/modules/web-acl/main.tf:37-60`) ; nouvel essai progressif sur 429 côté page (`web/app.js:95-113`).
- **Impact :** sous la limite WAF, deux IP occupent les deux exécutions de la prod. Les autres visiteurs reçoivent des 429, mieux présentés qu'avant. Le coût reste borné ; la disponibilité cède.
- **Recommandation :** une limite propre à `/api/ask` dès qu'un palier WAF le permet, plus basse que la limite globale ; une réservation en prod réglée sur le plafond budgétaire.
- **Solution alternative :** AWS WAF Challenge sur `/api/ask`.
  - Avantages : bloque l'automatisation simple.
  - Inconvénients : hors forfait gratuit (ADR-0051).
  - Effort M. _Renvoi : reliability (03), performance-efficiency (04)._

### [LOW] SEC-F2 — L'évaluation tourne avec le rôle de déploiement et installe le laboratoire (réactivé, étendu à la prod)
- **Preuve :** `.github/workflows/deploy-dev.yml:184-189` ; `.github/workflows/deploy-prod.yml:42-50` ; `pyproject.toml:43` (groupes par défaut `dev`, `local`, `lab`, `runtime`, dont `langfuse`, `pypdf`, Chroma, Ollama).
- **Impact :** à chaque fusion, et à chaque release, des dépendances inutiles à l'évaluation s'exécutent avec PowerUserAccess. Elles sont figées par `uv.lock`, mais une version compromise déjà verrouillée aurait tous les droits du déployeur.
- **Recommandation :** `uv sync --frozen --no-default-groups --group runtime` (plus ce dont les scripts d'évaluation ont besoin), et un rôle d'évaluation dédié : `InvokeAgentRuntime` sur l'endpoint candidat, `lambda:InvokeFunctionUrl` sur le BFF, lectures d'AgentCore Evaluations.

### [LOW] SEC-F11 — Dépôt public : les plans Terraform complets sont publiés en commentaire de PR et dans les journaux publics (statut tranché)
- **Preuve :** `gh repo view` donne `"visibility":"PUBLIC"`. `docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md:9` affirme encore « privé ». Plan entier dans le commentaire (`.github/workflows/pull-request.yml:122`, `:130`, jusqu'à 60 000 caractères) et fin du plan dans les journaux des Actions (`:104`), pour 16 couches dont `account` et `shared`.
- **Impact :** les politiques IAM, les ARN, les URL de Function, les identifiants de Runtime, de Gateway et de mémoire, et les noms de rôles sont publics. Tout est protégé par IAM et les valeurs sensibles sont masquées : c'est une aide à la reconnaissance, pas une faille. Mais l'ADR fonde une partie de son raisonnement sur un dépôt privé.
- **Recommandation :** corriger l'ADR-0056 ; ne publier dans le commentaire que le résumé (`Plan: …`) et la liste des ressources modifiées, et garder le détail dans un artefact du workflow.

### [LOW] SEC-F16 — Le hook de garde ne couvre ni le déclenchement de la prod, ni les verbes qui touchent l'IAM, la piste ou les budgets (nouveau)
- **Preuve :**
  - Règles : `.claude/hooks/guard_bash.py:21-34` (destructions, état Terraform, `everything.sh`, `env.sh`, suppressions AWS, push forcé) ; apply hors dev : `:37-54`.
  - Essai sur le hook, avec un JSON factice en entrée : aucune sortie, donc aucune demande de confirmation, pour `gh workflow run deploy-prod.yml --ref main`, `git push origin develop:main`, `aws cloudtrail stop-logging --name rag-account`, `aws iam attach-role-policy … AdministratorAccess` et `aws budgets update-budget-action …`. En revanche, `terraform -chdir=infra/envs/prod/agent apply` déclenche bien la demande.
  - `CLAUDE.md:57-59` : « Toujours demander : tout ce qui touche la prod », « le hook impose cette confirmation ».
- **Impact :** la promesse de `CLAUDE.md` n'est pas tenue pour la voie la plus simple vers la prod. Le workflow `deploy-prod` n'a pas d'approbateur (SEC-F15), donc un agent qui le déclenche déploie la prod sans confirmation humaine. Les verbes de neutralisation de la détection et d'élévation IAM passent aussi.
- **Recommandation :**
  - Ajouter des règles « ask » pour : `gh workflow run deploy-prod`, `gh pr merge` vers `main`, tout `git push` vers `main` ; `aws iam` (verbes d'écriture) ; `aws cloudtrail` (`stop-logging`, `update-trail`, `put-event-selectors`) ; `aws budgets` en écriture ; `aws … put-*`/`update-*` sur les couches sensibles.
  - Ajouter les cas à `tests/test_guard_bash.py`.
  - Le hook n'est pas une frontière de sécurité : SEC-F15 reste le vrai correctif.

### [LOW] SEC-F6 — Politique TLSv1 côté visiteurs (toujours ouvert)
- **Preuve :** `infra/modules/frontend/main.tf:205-207`, exception `:214` ; en direct, `"tls": "TLSv1"` sur `EL8GH7AWSP95D` et `E2EAI4K160VBL2` (`contexte/aws/cloudfront.json`) ; https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html
- **Impact :** faible, accepté par l'ADR-0032. La prod publique est désormais concernée elle aussi.
- **Recommandation :** en prod, un domaine propre, un certificat ACM et `TLSv1.2_2021`.
- **Solution alternative :** aucune sans domaine propre ; l'approche actuelle convient à une démo.

### [LOW] SEC-F7 — Le rôle de plan garde ReadOnlyAccess hors des conversations (toujours ouvert, partiel)
- **Preuve :** `infra/modules/github-oidc/main.tf:64-67` ; refus ajoutés `:88-139` ; plan lancé sur le code non fusionné (`.github/workflows/pull-request.yml:60-104`).
- **Impact :** inchangé. Une PR lit l'état Terraform (S3), les journaux Lambda sans contenu et toute la configuration. Avec un dépôt public, le plan qui en résulte est publié (SEC-F11). Atténuation : approbation exigée pour les workflows des contributeurs externes, sujet OIDC immuable.
- **Recommandation :** refuser `s3:GetObject` hors du bucket d'état ; à terme, ViewOnlyAccess complété des lectures nécessaires à Terraform.

### [LOW] SEC-F8 — Intégrité de la chaîne de livraison incomplète (toujours ouvert)
- **Preuve :** `.github/workflows/deploy-dev.yml:107`, `scripts/push-image.sh:30`, `scripts/everything.sh:213` (`--provenance=false --sbom=false`) ; `.github/workflows/pull-request.yml:43-44` (terraform-docs téléchargé sans empreinte). Critère : SEC06-BP06.
- **Impact :** aucune attestation ne relie l'image `rag-agent`, que la prod promeut, à son commit. La vérification « même empreinte que la dev » (`deploy-prod.yml:53-71`) garantit l'identité de l'image entre environnements, pas son origine.
- **Recommandation :** `actions/attest-build-provenance` sur l'image du Runtime (non soumise à la contrainte d'un manifeste unique de Lambda) ; SHA-256 de terraform-docs ; protections GitHub codifiées (SEC-F15).

### [LOW] SEC-F9 — Résultats de l'analyse ECR non exploités (toujours ouvert)
- **Preuve :** analyse à l'envoi active sur `rag-agent` (`contexte/aws/ecr.json`) ; aucune règle EventBridge dans `infra/`.
- **Impact :** une CVE critique de `python:3.13-slim` serait détectée, puis ignorée. pip-audit ne couvre que les paquets Python.
- **Recommandation :** une règle EventBridge « ECR Image Scan » (CRITICAL/HIGH) vers SNS, ou une vérification avant l'apply de la couche `agent` dans `deploy-dev`.

### [INFO] SEC-F14 — L'identifiant de session est la seule clé de la conversation (inchangé)
- **Preuve :** `src/rag_bff/handler.py:37` (33 à 100 caractères), `:99-102`, `:114-119` (`/api/forget`) ; `web/app.js` (UUID en `sessionStorage`).
- **Impact :** qui connaît l'identifiant peut relire ou effacer la conversation (1 h de relecture, 7 jours de conservation). L'identifiant est aléatoire et n'est pas journalisé par le BFF ni par le Runtime (`src/rag_app/runtime.py:47-80`) : risque faible et accepté.
- **Recommandation :** garder la fenêtre courte et vérifier que l'identifiant ne figure pas en clair dans les attributs de span de prod.

## Grille de critères
| id | critère | verdict | preuve |
|----|---------|---------|--------|
| SEC-01 | IAM au moindre privilège | Partial | Exemplaire pour les rôles d'exécution et la limite : `infra/modules/bff/main.tf:62-99`, `infra/modules/agent-runtime/main.tf:52-132`, `infra/shared/main.tf:33-157`. Restent PowerUserAccess `infra/modules/github-oidc/main.tf:175-178` (SEC-F1), suppression puis recréation de rôle `:228-241` (SEC-F12), ReadOnlyAccess `:64-67` (SEC-F7) |
| SEC-02 | Pas d'identifiants de longue durée ; SSM, rôles | Met | OIDC à sujet immuable `infra/modules/github-oidc/main.tf:13-54` (vérifié : `use_immutable_subject: true`) ; plus aucun secret en SSM `infra/shared/main.tf:165` ; gitleaks `.pre-commit-config.yaml:15-21` |
| SEC-03 | Chiffrement au repos | Met | 4 buckets SSE-S3 (`contexte/aws/s3.txt`) ; ECR KMS (`contexte/aws/ecr.json`) ; journaux chiffrés par défaut (`contexte/aws/journaux.json`) ; mémoire sous clé AWS (`infra/layers/agent/main.tf:91-99`) |
| SEC-04 | TLS imposé, pas de point d'accès en clair | Partial | `redirect-to-https` sur les deux distributions (`contexte/aws/cloudfront.json`) ; bucket de la piste HTTPS seulement `infra/account/main.tf:348-363` ; TLSv1 minimum côté visiteurs (SEC-F6) |
| SEC-05 | Segmentation et exposition minimale du réseau | Met | Aucun VPC ni port ouvert ; Runtime en `PUBLIC` pour la sortie seulement, entrée par SigV4 et politique de ressource `infra/modules/agent-runtime/main.tf:162-165`, `:192-217` |
| SEC-06 | Pas d'exposition publique des données ni des surfaces d'administration | Met | Blocage public complet sur les 4 buckets (`contexte/aws/s3.txt`) ; Runtime et Gateway en « Deny sauf principal » `infra/modules/agent-runtime/main.tf:192-217`, `infra/modules/agentcore-gateway/main.tf:134-161` ; Function URL `AWS_IAM` `infra/modules/bff/main.tf:169-174` |
| SEC-07 | Clés KMS gérées par le client et rotation, si pertinent | Partial | Absence motivée (coût, fichiers de la piste signés, plus aucun secret) : `infra/account/main.tf:265`, `:410` ; journaux avec contenu (dev) sous clé par défaut (`contexte/aws/journaux.json`) |
| SEC-08 | Authentification et autorisation des points d'accès exposés | Partial | Chaîne interne entièrement authentifiée : `infra/modules/frontend/main.tf:219-237`, `infra/modules/agent-runtime/main.tf:192-217`, `infra/modules/agentcore-gateway/main.tf:118-161`. Façade `/api/*` anonyme par conception, saturable (SEC-F5) ; session portée par le seul identifiant (SEC-F14) |
| SEC-09 | Validation des entrées, protection contre les injections | Met | `src/rag_bff/handler.py:81-102` ; filtre `src/rag_bff/guardrail.py:71-90` ; `infra/layers/agent/main.tf:135-139` ; Cedar `infra/layers/gateway/policies/*.cedar.tftpl` ; jeu adversarial bloquant `.github/workflows/deploy-dev.yml:197-221` ; front `web/app.js:39-82`, CSP `web/index.html:8` ; WAF `infra/modules/web-acl/main.tf:62-108` |
| SEC-10 | Contrôles de détection (CloudTrail, Config, GuardDuty, Security Hub) | Partial | Piste `infra/account/main.tf:373-413` (constatée multirégion et validée, `contexte/aws/cloudtrail.json`) ; ni GuardDuty, ni Access Analyzer, ni alerte (SEC-F3) |
| SEC-11 | Gestion des vulnérabilités des dépendances et de l'image | Partial | pip-audit `--strict` sans exception `.pre-commit-config.yaml:76-82`, résultat propre `contexte/pip-audit-prod.txt` ; bases par empreinte `Dockerfile.runtime:11`, `:14` ; Dependabot ; résultats ECR ignorés (SEC-F9) ; laboratoire installé en CI (SEC-F2) |
| SEC-12 | Secrets jamais journalisés ; données personnelles | Met | Journaux sans contenu `src/rag_bff/handler.py:180-182`, `src/rag_app/service.py:58-64`, `:108-111`, `src/rag_tools/handler.py:63-72` ; traces masquées en prod `infra/layers/agent/main.tf:73-89` ; 7 jours en dev, annoncés `web/index.html:61`, constatés `contexte/aws/journaux.json` ; piste sans le chemin normal `infra/account/main.tf:242-255` |
| SEC-13 | Authenticité des webhooks et rappels | N/A | Aucun webhook ni rappel entrant : seules entrées `/api/ask`, `/api/forget`, `/api/health` (`src/rag_bff/handler.py:127-132`) |
| SEC-14 | Sécurité de la CI/CD | Partial | OIDC, permissions minimales, actions par SHA (`.github/workflows/pull-request.yml:14-15`, `:60-66`) ; évaluation bloquante du candidat (`deploy-dev.yml:171-221`) ; mais branches non protégées et prod sans approbateur (SEC-F15), simulateur IAM hors CI (`docs/exploitation.md:83`), SEC-F2, SEC-F8, SEC-F16 |
| SEC-15 | Rayon d'impact contenu (rôles par service, frontières de compte et de réseau) | Partial | Un rôle par composant, limite commune, politiques de ressource (`infra/modules/bff/main.tf:55-60`, `infra/modules/agent-runtime/main.tf:45-50`, `infra/modules/agentcore-gateway/main.tf:43-48`) ; compte unique et déployeur commun à dev et prod (SEC-F4) |

Calcul :
- Met : SEC-02 (2,0), SEC-03 (1,5), SEC-05 (1,5), SEC-06 (2,0), SEC-09 (1,5), SEC-12 (1,0), soit 9,5.
- Partial : SEC-01 (2,0), SEC-04 (1,5), SEC-07 (1,0), SEC-08 (2,0), SEC-10 (1,0), SEC-11 (1,0), SEC-14 (1,0), SEC-15 (1,0), soit 10,5 × 0,5 = 5,25.
- Crédits : 14,75 sur 20,0 de poids applicables (SEC-13 N/A exclu), soit **74/100**, maturité 3.

## Améliorations prioritaires
| priorité | action | effort |
|----------|--------|--------|
| P1 | Ruleset sur `develop` et `main` (PR et contrôles requis, ni push forcé ni suppression) ; approbateur obligatoire sur l'environnement `prod`, `can_admins_bypass: false` ; réglages codifiés (SEC-F15) | S |
| P1 | Retirer `iam:CreateRole` et `iam:DeleteRole` du déployeur (ou au moins `DeleteRole`) ; cas ajouté au simulateur (SEC-F12) | S |
| P1 | IAM Access Analyzer, règle EventBridge sur `StopLogging`/`DeleteTrail`/`PutEventSelectors`/`CreateRole`/`DeleteRole`/`PutRolePolicy` vers SNS, GuardDuty (SEC-F3) | S |
| P2 | Un rôle d'évaluation dédié, puis des refus explicites pour le déployeur (Bedrock, mémoire, journaux de contenu, piste) ; ensuite, une politique par service à la place de PowerUserAccess (SEC-F1, SEC-F2) | M |
| P2 | Un rôle de déploiement par environnement, listes et ressources `rag-<env>-*` (SEC-F4) | M |
| P2 | `scripts/simulate_iam.py` lancé par la CI (job planifié avec le rôle de plan, ou étape de `deploy-dev`) | S |
| P2 | Hook de garde : `gh workflow run deploy-prod`, push et merge vers `main`, verbes d'écriture `aws iam`/`cloudtrail`/`budgets` (SEC-F16) | S |
| P3 | Limite de débit propre à `/api/ask` ; réservation de la prod réglée sur le budget (SEC-F5) | S |
| P3 | Commentaire de plan réduit au résumé ; ADR-0056 corrigé (dépôt public) (SEC-F11) ; restreindre ReadOnlyAccess du rôle de plan (SEC-F7) | S |
| P3 | Alerte sur les résultats ECR CRITICAL/HIGH (SEC-F9) ; attestation de provenance de l'image, empreinte de terraform-docs (SEC-F8) | S |
| P3 | Domaine propre et `TLSv1.2_2021` en prod (SEC-F6) | M |

## Notes et hypothèses
- **AWS en direct.** On s'appuie sur l'instantané `contexte/aws/` du 2026-12-02. La session SSO `rag-dev` a expiré pendant l'audit : aucune lecture complémentaire (limites de permissions réelles par `iam get-role`, GuardDuty, Access Analyzer, blocage public au niveau du compte) n'a pu être faite. Dans `contexte/aws/iam-roles.json`, la limite apparaît à `null` pour tous les rôles. C'est vraisemblablement parce que `ListRoles` ne renvoie pas la limite de permissions : ce champ n'est donc **pas** une preuve d'absence. La présence de la limite repose sur le code (`permissions_boundary = …` dans chaque module) et sur le simulateur (36/36, `docs/exploitation.md:83`, non rejoué).
- **GitHub.** Lu en lecture seule par `gh` : visibilité publique, aucune protection de branche ni ruleset, environnements à simple politique de branche, `DEV_DEPLOY_ENABLED=true`, sujet OIDC immuable, approbation des workflows de tous les contributeurs externes, un seul collaborateur (admin).
- **Résidu de SEC-F12.** Il repose sur le code (aucune condition sur la confiance passée à `CreateRole`) et sur la référence d'autorisation d'IAM (`DeleteRole` accepte `iam:PermissionsBoundary`). Il n'a pas été rejoué par le simulateur : `iam simulate-*` est hors des verbes autorisés pour cet audit.
- **Hook de garde.** Essayé localement en lui passant un JSON sur l'entrée standard (`python3 -I`), sans exécuter aucune des commandes testées.
- **Couverture.** Modules et couches account, shared, github-oidc, agent, bff, prompt-guardrail, agent-runtime, agentcore-gateway (politiques de ressource et Cedar), frontend, web-acl ; code `src/rag_bff`, `src/rag_app` (service, runtime), `src/rag_tools/handler.py` ; `web/` ; les trois workflows ; pre-commit ; `Dockerfile.runtime` ; `scripts/simulate_iam.py`, `scripts/evaluate_adversarial.py` ; hook et `CLAUDE.md` ; ADR-0090 et ADR-0096. Non relus en profondeur : couches data, tools, observability, scripts du cycle de vie, `redteam/`.
- **Analyseurs repris du paquet** : checkov (470 / 0 / 93 exceptions ; celles touchant la sécurité qui ont été relues sont motivées : piste, BFF, guardrail, façade), tflint (0), pip-audit (propre), ruff (0). trivy et tfsec sont absents du poste.
- **Injection de prompt.** L'impact reste borné : outils en lecture seule sur un corpus public, Cedar, rendu en texte, CSP stricte. Le filtre en détection et en mode « fail-open » est une décision mesurée (ADR-0096) : il n'est pas compté comme un défaut.
