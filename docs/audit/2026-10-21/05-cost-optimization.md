# Optimisation des coûts (05) — Audit

**Score :** 89/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** medium
**Applicable :** oui

## Charte et périmètre

Capacité à fournir le résultat attendu au coût le plus bas : éviter le gaspillage, dimensionner au plus juste, choisir le bon modèle de tarification, rendre les coûts visibles et attribuables, maîtriser la dépense dans le temps. Ancrage : pilier *Cost Optimization* du AWS Well-Architected Framework (COST01 gestion financière, COST03 attribution, COST06 dimensionnement), consulté via le serveur MCP de documentation AWS.

Ne couvre PAS : le réglage fin des performances (→ Efficacité des performances, 04 ; seul l'arbitrage prix/performance est traité ici), la justesse de la mise à l'échelle (→ Scalabilité, 11), la résistance aux abus en tant que contrôle de sécurité (→ Sécurité, 02 ; ici seul l'effet sur la facture est noté).

Périmètre audité : `infra/` (8 modules, 6 couches), `src/rag_app/`, `.github/workflows/`, `evaluate.py`, ADR 0021-0059, `docs/roadmap-production.md`, extraits ciblés de `APPRENTISSAGE.md`. Scripts du laboratoire (V1-V4) hors périmètre. Mode statique, sans appel AWS.

Contexte : démo publique, budget cible < 20-30 €/mois (ADR-0021), un compte, dev seul déployé, prod prévue avec les mêmes modules (ADR-0028). Dépense constatée : 0,66 $ au 21 octobre pour le mois en cours (`APPRENTISSAGE.md:4003`).

## Points forts

- **Architecture 100 % à l'usage, ~0 € au repos** : Lambda conteneur ARM64 (Graviton), S3 Vectors, Bedrock à la demande, aucune capacité provisionnée ni NAT ni VPC. — _preuves : `infra/modules/rag-api/variables.tf:21-30`, `infra/modules/rag-api/main.tf:124`, `docs/adr/0021-objectif-de-production-demo-publique-budget-inferieur-a-30-p.md:24`, `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:28`_
- **Choix des services fondé sur le coût et documenté** : S3 Vectors plutôt qu'OpenSearch Serverless (≥ 170 €/mois écarté), Claude Haiku 4.5 choisi par la mesure (~0,003 $ par question). — _preuves : `docs/adr/0023-amazon-s3-vectors-comme-base-vectorielle.md:21`, `APPRENTISSAGE.md:2505`_
- **Forfait CloudFront gratuit** (CDN + WAF à 0 $/mois, sans dépassement facturé) au lieu d'environ 10 $/mois de WAF à l'usage, codé dans Terraform (abonnement importé). — _preuves : `infra/envs/dev/edge/main.tf:41-48`, `infra/envs/dev/edge/variables.tf:25-28`, `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:9`, `docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md:35`_
- **Coupe-circuit budgétaire automatique, testé de bout en bout** : budget mensuel en consommation brute (crédits et remboursements exclus), alertes à 50 %/80 % du réel et 100 % de la prévision, Budgets Action `APPLY_IAM_POLICY` en approbation `AUTOMATIC` qui refuse Bedrock au rôle de la Lambda ; déclenchement, refus IAM et remise en état vérifiés le 2026-10-21. — _preuves : `infra/modules/budget-guard/main.tf:81-115`, `infra/modules/budget-guard/main.tf:90-93`, `infra/modules/budget-guard/main.tf:118-143`, `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:42`, `APPRENTISSAGE.md:4003-4016`_
- **Prérequis caché découvert par le test** (Cost Explorer jamais ouvert → budget à 0 $ → coupe-circuit inopérant) et inscrit dans l'ADR comme étape de création de compte. — _preuve : `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:23`_
- **Bornes de coût dans le code** : longueur de question (500 caractères), tokens de sortie explicites (800, sinon Bedrock réserve le maximum), nombre d'étapes du graphe (10) ; graphe construit une fois par environnement d'exécution. — _preuves : `src/rag_app/config.py:31`, `src/rag_app/config.py:49-50`, `infra/envs/dev/app/main.tf:77-79`, `src/rag_app/handler.py:34`_
- **Réservation de concurrence à 1 en dev** : plafond mécanique du débit d'appels Bedrock. — _preuve : `infra/envs/dev/app/terraform.tfvars:6`, `infra/modules/rag-api/main.tf:108`_
- **Cycles de vie du stockage** : ECR (images sans étiquette expirées à 1 jour, 10 images conservées), état Terraform (anciennes versions expirées à 90 jours, envois multiparties abandonnés purgés à 7 jours), journaux Lambda à 30 jours. — _preuves : `infra/modules/container-registry/main.tf:26-54`, `infra/bootstrap/main.tf:57-73`, `infra/modules/rag-api/main.tf:9-11`, `infra/modules/rag-api/variables.tf:66-70`_
- **Coût unitaire mesuré et suivi** : coût par question mesuré (calcul ≈ 0,00003 $, Bedrock ≈ 0,0027 $), métriques de tokens tirées des journaux, alarme de coût Bedrock estimé (> 1 $ / 24 h) et widget « coût estimé » au tableau de bord. — _preuves : `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:17`, `infra/modules/observability/main.tf:50-58`, `infra/modules/observability/main.tf:168-206`, `infra/modules/observability/main.tf:228-238`_
- **Observabilité sobre et motivée** : pas de journaux WAF/CloudFront ni de X-Ray (exceptions checkov motivées par le coût), 6 alarmes et 5 métriques dans l'offre gratuite permanente de CloudWatch, clés KMS dédiées évitées (~1 $/mois chacune). — _preuves : `docs/audit/2026-10-21/contexte/checkov-skipped.txt` (CKV2_AWS_31, CKV_AWS_86, CKV_AWS_50, CKV_AWS_158, CKV_AWS_145, CKV_AWS_26), `docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md:33`_
- **CI économe** : commits de documentation seule ignorés par le déploiement ; construction de l'image sur un exécuteur ARM natif (pas d'émulation). — _preuves : `.github/workflows/deploy-dev.yml:12`, `.github/workflows/deploy-dev.yml:31`_

## Faiblesses / constats

### [MEDIUM] COST-F1 — Coût dominant (Bedrock) non attribuable par environnement ; attribution par étiquettes non activée ni codifiée

- **Preuves :**
  - Bedrock est appelé par les profils d'inférence **système** inter-régions (`eu.…`), non étiquetables : `infra/envs/dev/app/main.tf:48-50`. Or Bedrock pèse ~99 % du coût par question : `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:17`, `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:9`.
  - Étiquettes `default_tags` cohérentes (Project, Environment, Component, ManagedBy, Repository) sur toutes les couches : `infra/envs/dev/app/providers.tf:4-12` (idem data, edge, observability, shared, bootstrap), mais aucune ressource `aws_ce_cost_allocation_tag` dans `infra/` (recherche `grep -rn 'cost_allocation\|aws_ce_' infra` : 0 résultat) et aucune trace documentée de leur activation dans Billing.
  - La documentation annonce « tags de coûts » et une étiquette `Owner` qui n'existe pas dans le code : `docs/architecture/07-production-aws.md:185`, `docs/roadmap-production.md:70`.
  - Budget au niveau du **compte entier**, ne protégeant que le rôle dev : `infra/envs/dev/observability/main.tf:37-46` ; limite reconnue : `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:41`.
  - Référence : [COST03-BP02 Add organization information to cost and usage](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/cost_monitor_usage_org_information.html) ; [Application inference profiles — cost attribution](https://docs.aws.amazon.com/bedrock/latest/userguide/cost-mgmt-application-inference-profiles.html).
- **Impact :** aujourd'hui sans conséquence (un seul environnement). Dès la prod dans le même compte (ADR-0028), la dépense Bedrock de dev et de prod sera indiscernable dans Cost Explorer ; un budget filtré par environnement sera impossible ; un emballement en dev consommera le budget commun et déclenchera (si les deux rôles sont protégés) la coupure de la prod, ou (sinon) laissera la prod sans coupe-circuit.
- **Recommandation :** avant P7 : (1) créer un **profil d'inférence applicatif** par environnement et par modèle (copie du profil `eu.`), étiqueté `Environment`, et le passer à la Lambda à la place de l'identifiant système (adapter la politique IAM) ; (2) activer les étiquettes `Project`/`Environment` comme étiquettes de répartition des coûts dans Terraform (`aws_ce_cost_allocation_tag`) ; (3) déplacer `budget-guard` dans une couche de compte avec un budget global + un budget par environnement filtré par étiquette, chaque Budgets Action ne protégeant que le rôle de son environnement ; (4) aligner la documentation (étiquette `Owner` ajoutée ou retirée de la feuille de route).
- **Solution alternative :** passer à deux comptes (AWS Organizations, compte dev et compte prod) : attribution native par compte sans dépendre des étiquettes, budgets et coupe-circuits indépendants. Avantages : isolation forte (aussi pour la sécurité), attribution exacte de tous les coûts, y compris non étiquetables. Inconvénients : Organizations, Identity Center, rôles OIDC par compte, ce qu'ADR-0028 avait écarté pour la démo. Effort : L. Impact croisé : security +, operational-excellence −/+ (plus d'administration), architecture +.

### [MEDIUM] COST-F2 — Fenêtre de dépassement du coupe-circuit : le budget de 20 $ n'est pas un plafond strict

- **Preuves :**
  - Données de Budgets mises à jour « quelques fois par jour », délai de plusieurs heures reconnu : `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:40`, alors que la conséquence affichée est « dépense Bedrock bornée mécaniquement à ~20 $/mois » : même fichier, ligne 37.
  - L'alarme réactive (minutes) ne fait que notifier par SNS, sans action automatique : `infra/modules/observability/main.tf:168-176` ; l'option « alarme → action automatique » a été écartée : `docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md:31`.
  - Débit maximal soutenable : 1 exécution réservée (`infra/envs/dev/app/terraform.tfvars:6`), 1,5 à 2,2 s par question à chaud et ≈ 0,0027 $ par question (`docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:15-17`) ; limite WAF de 30 requêtes / 5 min **par IP** (`infra/envs/dev/edge/variables.tf:19-23`), qu'une poignée d'adresses suffit à contourner.
- **Impact (estimation de l'auditeur) :** une saturation distribuée produit environ 1 600 à 2 400 questions par heure, soit **≈ 4 à 6,5 $/h** au coût typique (davantage pour des questions conçues pour maximiser les tokens, jusqu'à 10 étapes et 800 tokens de sortie par appel). Avec un délai de détection de Budgets de l'ordre de 8 à 12 h, le dépassement au-delà des 20 $ peut atteindre **plusieurs dizaines de dollars**, soit 2 à 3 fois le budget cible, avant que la coupure n'intervienne. Le risque est borné (pas `Critical`), mais l'engagement « < 20-30 €/mois » n'est pas garanti mécaniquement. La réservation à 2 prévue en prod (ADR-0026) double ce débit.
- **Recommandation :** brancher une action **automatique** sur l'alarme de coût estimé (déjà calculée et testée) : règle EventBridge sur le passage en `ALARM` de `rag-<env>-bedrock-cost-daily` → document SSM Automation (`aws:executeAwsApi` `iam:AttachRolePolicy` de la politique `rag-<env>-deny-bedrock` existante), sans code applicatif ; conserver Budgets comme filet de sécurité de dernier niveau. Revoir le seuil journalier (1 $ / 24 h) au regard du budget mensuel, et ajouter une seconde alarme sur une période courte (ex. 1 h) pour réagir en minutes.
- **Solution alternative :** quota applicatif de questions par jour (compteur atomique, ex. DynamoDB à la demande) vérifié par le gestionnaire avant tout appel Bedrock, renvoyant 429 au-delà. Avantages : plafond strict et immédiat, indépendant de la latence de facturation ; message clair à l'utilisateur. Inconvénients : un composant et une dépendance de plus sur le chemin critique, quelques centimes par mois, code à tester. Effort : M. Impact croisé : security + (abus), reliability −/+ (dépendance supplémentaire), cost +.

### [LOW] COST-F3 — Mémoire Lambda : 80 % inutilisée, réglage empirique reporté

- **Preuves :** 209 Mo utilisés sur 1024 Mo, décision de conserver sans essai d'autres tailles, réévaluation par Power Tuning reportée à P7 : `docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md:17`, `:21`, `:35` ; défaut du module `infra/modules/rag-api/variables.tf:32-36`. Référence : [COST06 Select the correct resource type, size, and number](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/select-the-correct-resource-type-size-and-number.html) ; [re:Post — Right-size memory configuration](https://repost.aws/knowledge-center/lambda-reduce-costs).
- **Impact :** faible (le calcul pèse ~1 % du coût par question, raisonnement valable) ; l'argument « démarrage à froid plus lent » sous 1024 Mo n'est pas mesuré.
- **Recommandation :** exécuter AWS Lambda Power Tuning (512 / 768 / 1024 / 1536 Mo) en P7 sur le jeu `eval_questions.json` et consigner le résultat dans ADR-0048 (qu'il confirme ou non 1024 Mo).
- **Solution alternative :** aucune nécessaire : le compromis actuel est raisonnable tant que Bedrock domine ; seule la preuve manque.

### [LOW] COST-F4 — Estimation du coût Bedrock : prix codés en dur et périmètre partiel

- **Preuves :** prix Haiku 4.5 en dur (1,10 $ / 5,50 $ par million de tokens) : `infra/modules/observability/variables.tf:49-59` ; expression de coût limitée à la génération : `infra/modules/observability/main.tf:8-9` ; limite reconnue : `docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md:34`. Le modèle est une variable d'une autre couche (`infra/envs/dev/app/variables.tf:29-33`) sans lien avec ces prix.
- **Impact :** un changement de modèle (ex. Sonnet, ~3× plus cher) ou de prix fausserait silencieusement l'alarme de coût et le tableau de bord, qui deviendraient la première ligne de défense si COST-F2 est corrigé.
- **Recommandation :** publier les prix avec l'identifiant du modèle dans le contrat SSM de la couche app (ou une table `model → prix` validée) et les lire dans la couche observability ; ajouter les tokens d'embedding si leur part n'est plus négligeable.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F5 — `PriceClass_All` codé en dur, indépendamment du forfait

- **Preuves :** `price_class = "PriceClass_All"` en dur : `infra/envs/dev/edge/main.tf:36`, alors que le forfait est optionnel (`count = var.pricing_plan_tier == null ? 0 : 1`) : `infra/envs/dev/edge/main.tf:42` ; défaut du module plus économique `PriceClass_100` : `infra/modules/frontend/variables.tf:48-51`.
- **Impact :** si le forfait est abandonné (`pricing_plan_tier = null`, retour au paiement à l'usage, ou prod sur un forfait différent), la distribution garderait la classe de prix la plus chère (tous les points de présence) sans décision explicite.
- **Recommandation :** `price_class = var.pricing_plan_tier == null ? "PriceClass_100" : "PriceClass_All"`.
- **Solution alternative :** aucune nécessaire.

### [LOW] COST-F6 — Détection d'anomalies de coûts non codifiée

- **Preuves :** aucune ressource `aws_ce_anomaly_monitor` / `aws_ce_anomaly_subscription` dans `infra/` (recherche `grep -rn 'anomaly\|aws_ce_' infra` : 0 résultat). Référence : [AWS Cost Anomaly Detection](https://aws.amazon.com/aws-cost-management/aws-cost-anomaly-detection/).
- **Impact :** faible : Budgets et l'alarme de coût couvrent Bedrock ; mais une dérive sur un autre service (ex. requêtes S3 Vectors, CloudWatch, ECR) passerait inaperçue jusqu'aux seuils de 50 % du budget. Un moniteur de service AWS peut avoir été activé automatiquement à l'ouverture de Cost Explorer (2026-10-20), ce qui n'est pas vérifiable en mode statique.
- **Recommandation :** déclarer un moniteur par service et un abonnement à seuil faible (ex. 1 $) vers le sujet SNS `alerts` (gratuit), dans Terraform pour la reproductibilité en prod.
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| COST-01 | Modèle de tarification adapté à l'usage (serverless/à la demande vs provisionné/Savings Plans) | Met | `infra/modules/rag-api/variables.tf:21-30` ; `infra/envs/dev/edge/main.tf:41-48` ; `docs/adr/0048-…:28` ; `docs/adr/0021-…:24` |
| COST-02 | Aucune ressource inactive/surdimensionnée ; preuves de dimensionnement | Partial | `docs/adr/0048-…:17,21,35` ; `infra/modules/rag-api/variables.tf:32-36` — mesure réelle et arbitrage chiffré, mais 80 % de mémoire inutilisée et aucun essai d'autres tailles (COST-F3) |
| COST-03 | Mise à zéro / arrêt automatique pour le hors-prod et les charges en rafales | Met | `infra/modules/rag-api/main.tf:96-108` (Lambda sans concurrence provisionnée) ; `docs/adr/0021-…:24` ; `docs/adr/0023-…:26` |
| COST-04 | Cycles de vie du stockage (tiering, expiration, conservation des journaux bornée) | Met | `infra/modules/container-registry/main.tf:26-54` ; `infra/bootstrap/main.tf:57-73` ; `infra/modules/rag-api/variables.tf:66-70` ; `infra/modules/frontend/main.tf:42` (absence de cycle de vie motivée : pas de versionnage) |
| COST-05 | Étiquettes de répartition des coûts / stratégie d'attribution | Partial | `infra/envs/dev/app/providers.tf:4-12` (étiquettes cohérentes) ; mais Bedrock non attribuable `infra/envs/dev/app/main.tf:48-50`, aucune activation codifiée (COST-F1) |
| COST-06 | Budgets/alertes ou détection d'anomalies de coûts | Met | `infra/modules/budget-guard/main.tf:81-143` ; `infra/modules/observability/main.tf:168-206` ; `docs/adr/0054-…:42` ; `APPRENTISSAGE.md:4003-4016` (limites : COST-F2, COST-F6) |
| COST-07 | Évite les fonctionnalités managées coûteuses quand une option moins chère convient (justifié) | Met | `docs/adr/0051-…:9,35` ; `docs/adr/0023-…:21` ; `infra/modules/vector-store/main.tf:9` ; `_context/scans/checkov-skipped.txt` (CKV_AWS_145, CKV_AWS_158, CKV_AWS_26, CKV_AWS_117) |
| COST-08 | Coûts de transfert de données pris en compte (inter-AZ/région/NAT) | Met | `infra/modules/rag-api/main.tf:124` (pas de VPC ni NAT) ; `infra/envs/dev/edge/main.tf:41-48` (transfert CDN inclus au forfait, 100 Go/mois, `docs/adr/0051-…:9`) ; région unique `infra/envs/dev/app/variables.tf:13-17` |
| COST-09 | Environnements éphémères/dev détruits ou planifiés | Met | `docs/adr/0021-…:24` ; `APPRENTISSAGE.md:4003` (0,66 $ au 21 du mois) — dev entièrement à l'usage, coût au repos quasi nul : rien à planifier |
| COST-10 | Coût de l'observabilité borné (rétention, échantillonnage) | Met | `infra/modules/rag-api/main.tf:9-14` ; `infra/modules/rag-api/main.tf:116-121` ; `docs/adr/0053-…:33` ; `docs/adr/0055-…:27` ; `_context/scans/checkov-skipped.txt` (CKV2_AWS_31, CKV_AWS_86, CKV_AWS_50) |
| COST-11 | Usage efficace par unité de valeur métier (métrique indicative) | Met | `docs/adr/0048-…:17` ; `APPRENTISSAGE.md:3208` ; `infra/modules/observability/main.tf:50-58,228-238` |

Calcul : crédits = 1,5 + 0,75 + 1 + 1,5 + 0,5 + 1 + 1 + 1 + 0,5 + 1 + 0,5 = 10,25 ; poids applicables = 11,5 ; score = 100 × 10,25 / 11,5 = 89,1 → **89** (maturité 4).

## Améliorations priorisées

| priorité | action | effort |
|----------|--------|--------|
| P1 | COST-F2 : action automatique sur l'alarme de coût estimé (EventBridge → SSM Automation qui attache `rag-<env>-deny-bedrock`), seconde alarme sur 1 h ; Budgets reste le dernier filet | M |
| P1 | COST-F1 (avant la prod) : profils d'inférence applicatifs étiquetés par environnement, activation des étiquettes de répartition dans Terraform, couche de compte pour `budget-guard` avec budgets par environnement | M |
| P2 | COST-F5 : classe de prix conditionnée au forfait | S |
| P2 | COST-F4 : prix du modèle publiés avec son identifiant (contrat SSM) et lus par la couche observability | S |
| P3 | COST-F3 : Power Tuning en P7, résultat consigné dans ADR-0048 | S |
| P3 | COST-F6 : moniteur d'anomalies de coûts + abonnement SNS dans Terraform | S |
| P3 | Aligner la documentation sur le code (étiquette `Owner`, « tags de coûts ») | S |

## Notes et hypothèses

- Mode statique : aucune vérification en direct de la facture par service, de l'activation des étiquettes de répartition, d'un éventuel moniteur d'anomalies créé automatiquement, ni de la rétention réelle des groupes de journaux. Ces points sont notés d'après le code et la documentation ; la couverture est donc estimée à 90 %.
- Les mesures de coût (0,0027 $ par question, 209 Mo de mémoire, 0,66 $ de dépense mensuelle) proviennent des ADR et du journal `APPRENTISSAGE.md` ; elles sont cohérentes entre elles, mais l'auditeur ne les a pas reproduites.
- COST-F2 repose sur une estimation de l'auditeur (débit maximal × délai de Budgets) ; le délai réel de Budgets n'est pas garanti par AWS. Le constat est classé `Medium` et non `Critical` : la dépense reste bornée (concurrence 1, WAF, limites applicatives, coupure finale automatique et testée).
- Recoupements : COST-F2 concerne aussi la Sécurité (02, résistance aux abus) et la Fiabilité (03) ; il est noté ici seulement, comme pilier le plus pertinent. COST-F1 recoupe l'Architecture (07) et la Modularité (09) pour le passage de `budget-guard` dans une couche de compte.
- Exceptions checkov motivées par le coût (KMS dédié, journaux WAF/CloudFront, X-Ray, VPC) jugées pertinentes pour ce contexte ; leur effet sur la sécurité et l'auditabilité relève des piliers 02 et 01.
- LangFuse (SaaS) sans échantillonnage, justifié par l'offre gratuite (`docs/adr/0055-…:27`) ; le comportement au-delà du quota gratuit n'est pas documenté dans le dépôt.
- Le compte est suspendu pour Bedrock depuis le 2026-10-19 (inventaire) : la dépense actuelle n'est pas représentative d'un trafic réel.
- Ancrage documentaire : serveur MCP de documentation AWS disponible et utilisé (COST03-BP02, COST06, profils d'inférence applicatifs Bedrock, Cost Anomaly Detection, rétention CloudWatch Logs, Lambda Power Tuning).
