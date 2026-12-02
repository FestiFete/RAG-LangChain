# Architecture Decision Records (ADR)

Un **ADR** consigne une décision d'architecture : son **contexte**, la **décision**, les **options écartées** et ses **conséquences**. On ne modifie pas un ADR accepté : une nouvelle décision crée un nouvel ADR qui le **remplace** (statut « Remplacé par ADR-XXXX »).

Format inspiré de [MADR](https://adr.github.io/madr/). Modèle : [`template.md`](template.md).

| ADR | Décision | Statut | Phase |
|---|---|---|---|
| [ADR-0001](0001-corpus-la-constitution-de-1958-version-du-8-mars-2024.md) | Corpus : la Constitution de 1958, version du 8 mars 2024 | Accepté | V1 |
| [ADR-0002](0002-execution-100-locale-avec-ollama-qwen3-8b-bge-m3.md) | Exécution 100 % locale avec Ollama (qwen3:8b, bge-m3) | Remplacé par ADR-0022 (en production) | V1 |
| [ADR-0003](0003-python-3-13-uv-et-environnement-virtuel-par-projet.md) | Python 3.13, uv et environnement virtuel par projet | Accepté | V1 |
| [ADR-0004](0004-chroma-persiste-sur-disque-indexation-et-question-separees.md) | Chroma persisté sur disque, indexation et question séparées | Remplacé par ADR-0023 (en production) | V1 |
| [ADR-0005](0005-loader-pdf-maison-avec-pypdf-abandon-de-langchain-community.md) | Loader PDF maison avec pypdf (abandon de langchain-community) | Modifié par ADR-0018 | V1 |
| [ADR-0006](0006-decoupage-recursif-de-1000-caracteres-avec-150-de-chevauchem.md) | Découpage récursif de 1000 caractères avec 150 de chevauchement | Remplacé par ADR-0018 | V1 |
| [ADR-0007](0007-chaine-lcel-en-deux-etapes-pour-la-v1.md) | Chaîne LCEL en deux étapes pour la V1 | Accepté | V1 |
| [ADR-0008](0008-evaluation-par-un-jeu-de-reference-et-des-metriques-separees.md) | Évaluation par un jeu de référence et des métriques séparées | Accepté | V1 |
| [ADR-0009](0009-k-1-pour-la-v1.md) | k = 1 pour la V1 | Accepté (V1 uniquement) | V1 |
| [ADR-0010](0010-langgraph-pour-la-v2.md) | LangGraph pour la V2 | Accepté | V2 |
| [ADR-0011](0011-rag-correctif-graphe-avant-l-agent-a-outils.md) | RAG correctif (graphe) avant l'agent à outils | Accepté | V3 |
| [ADR-0012](0012-correcteur-de-pertinence-en-sortie-structuree-consigne-au-mo.md) | Correcteur de pertinence en sortie structurée, consigne « au moins une phrase » | Accepté | V3 |
| [ADR-0013](0013-routeur-hybride-regex-pour-les-articles-llm-booleen-pour-le-.md) | Routeur hybride : regex pour les articles, LLM booléen pour le hors-sujet | Accepté | V3 |
| [ADR-0014](0014-agent-a-outils-avec-premier-appel-impose-par-le-graphe.md) | Agent à outils avec premier appel imposé par le graphe | Accepté | V3 bis |
| [ADR-0015](0015-langfuse-cloud-plutot-qu-auto-heberge.md) | LangFuse Cloud plutôt qu'auto-hébergé | Accepté | V4 |
| [ADR-0016](0016-llm-juge-de-fidelite-sans-la-question-meta-evalue.md) | LLM juge de fidélité sans la question, méta-évalué | Accepté | V4 |
| [ADR-0017](0017-refus-traites-de-facon-deterministe-dans-le-juge.md) | Refus traités de façon déterministe dans le juge | Accepté, modifié par ADR-0038 | V4 |
| [ADR-0018](0018-decoupage-structurel-un-chunk-par-article-alineas-numerotes-.md) | Découpage structurel : un chunk par article, alinéas numérotés (pymupdf4llm) | Accepté | Piste 1 |
| [ADR-0019](0019-rejet-de-la-recherche-hybride-bm25-embeddings.md) | Rejet de la recherche hybride BM25 + embeddings | Rejeté | Piste 1 |
| [ADR-0020](0020-recherche-exacte-d-article-par-filtre-de-metadonnee.md) | Recherche exacte d'article par filtre de métadonnée | Accepté | Piste 1 |
| [ADR-0021](0021-objectif-de-production-demo-publique-budget-inferieur-a-30-p.md) | Objectif de production : démo publique, budget inférieur à 30 € par mois | Accepté | Production |
| [ADR-0022](0022-amazon-bedrock-pour-la-generation-le-juge-et-les-embeddings.md) | Amazon Bedrock pour la génération, le juge et les embeddings | Accepté | Production |
| [ADR-0023](0023-amazon-s3-vectors-comme-base-vectorielle.md) | Amazon S3 Vectors comme base vectorielle | Accepté, précisé par ADR-0101 | Production |
| [ADR-0024](0024-aws-lambda-image-conteneur-exposee-par-une-function-url-derr.md) | AWS Lambda (image conteneur) exposée par une Function URL derrière CloudFront (OAC) | Accepté | Production |
| [ADR-0025](0025-interface-page-statique-sur-s3-servie-par-cloudfront.md) | Interface : page statique sur S3, servie par CloudFront | Accepté | Production |
| [ADR-0026](0026-defense-en-profondeur-contre-les-abus-et-l-emballement-des-c.md) | Défense en profondeur contre les abus et l'emballement des coûts | Accepté | Production |
| [ADR-0027](0027-terraform-modulaire-organise-en-couches-a-etats-separes.md) | Terraform modulaire, organisé en couches à états séparés | Accepté | Production |
| [ADR-0028](0028-environnements-dev-et-prod-dans-un-compte-compte-parametre.md) | Environnements dev et prod dans un compte, compte paramétré | Accepté | Production |
| [ADR-0029](0029-ci-cd-avec-github-actions-oidc-et-evaluation-avant-la-produc.md) | CI/CD avec GitHub Actions, OIDC et évaluation avant la production | Accepté | Production |
| [ADR-0030](0030-region-aws-paris-eu-west-3.md) | Région AWS Paris (eu-west-3) | Accepté (sous réserve de vérification) | Production |
| [ADR-0031](0031-observabilite-cloudwatch-et-langfuse-secrets-dans-ssm-parame.md) | Observabilité : CloudWatch et LangFuse, secrets dans SSM Parameter Store | Accepté | Production |
| [ADR-0032](0032-nom-de-domaine-adresse-cloudfront-par-defaut.md) | Nom de domaine : adresse CloudFront par défaut | Accepté | Production |
| [ADR-0033](0033-version-deployee-agent-a-outils-sur-le-decoupage-par-article.md) | Version déployée : agent à outils sur le découpage par article | Accepté (à confirmer avec Bedrock) | Production |
| [ADR-0034](0034-abstraction-du-fournisseur-de-modeles-ollama-ou-bedrock.md) | Abstraction du fournisseur de modèles (Ollama ou Bedrock) | Accepté | Production |
| [ADR-0035](0035-serveur-mcp-aws-manage-en-lecture-seule-point-d-acces-ue.md) | Serveur MCP AWS managé, en lecture seule, point d'accès UE | Accepté, modifié par ADR-0091 | Production (P0) |
| [ADR-0036](0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md) | Code de production dans un paquet `src/rag_app`, à côté du laboratoire | Accepté | Production (P1) |
| [ADR-0037](0037-embeddings-de-production-cohere-embed-v4-via-profil-eu.md) | Embeddings de production : Cohere Embed v4 via profil `eu.` | Accepté (précise ADR-0022), précisé par ADR-0101 | Production (P1.2) |
| [ADR-0038](0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md) | Modèle de génération : Claude Haiku 4.5 via profil `eu.` | Accepté (précise ADR-0022, ADR-0033) | Production (P1.3) |
| [ADR-0039](0039-point-d-entree-lambda-gestionnaire-simple-sans-streaming.md) | Point d'entrée Lambda : gestionnaire simple, sans streaming | Accepté | Production (P1.4) |
| [ADR-0040](0040-outillage-iac-pre-commit-tflint-checkov-gitleaks-et-mcp-terraform-hashicorp.md) | Outillage IaC : pre-commit, tflint, checkov, gitleaks et MCP Terraform de HashiCorp | Accepté, modifié par ADR-0091 | Production (P2.1) |
| [ADR-0041](0041-etat-terraform-bucket-s3-amorce-sse-s3-verrouillage-natif.md) | État Terraform : bucket S3 amorcé, SSE-S3, verrouillage natif | Accepté | Production (P2.2) |
| [ADR-0042](0042-acces-s3-vectors-identifiants-deterministes-et-sur-echantillonnage.md) | Accès à S3 Vectors : identifiants déterministes et sur-échantillonnage | Accepté | Production (P2.4) |
| [ADR-0043](0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md) | Quota Lambda : retour à la valeur par défaut par ticket, réservation différée | Accepté (précise ADR-0026) | Production (P3.1) |
| [ADR-0044](0044-registre-d-images-ecr-partage-etiquettes-immuables.md) | Registre d'images : un dépôt ECR partagé, étiquettes immuables | Accepté | Production (P3.2) |
| [ADR-0045](0045-image-lambda-arm64-dependances-de-production-separees.md) | Image de la Lambda : ARM64, base figée, dépendances de production séparées | Accepté | Production (P3.3) |
| [ADR-0046](0046-refus-pur-sans-sources-regle-deterministe.md) | Refus pur sans sources : règle déterministe | Accepté | Production (P3.3 bis) |
| [ADR-0047](0047-module-rag-api-iam-au-plus-juste-function-url-iam-image-par-empreinte.md) | Module `rag-api` : IAM au plus juste, Function URL IAM, image par empreinte | Accepté | Production (P3.4) |
| [ADR-0048](0048-memoire-lambda-1024-mo-conservee-apres-mesure.md) | Mémoire de la Lambda : 1024 Mo conservés après mesure | Accepté | Production (P3.5) |
| [ADR-0049](0049-page-de-demonstration-statique-sans-framework.md) | Page de démonstration : statique, sans framework, rendu sans HTML | Accepté | Production (P4.1) |
| [ADR-0050](0050-facade-cloudfront-deux-origines-privees-oac-en-tetes-de-securite.md) | Façade CloudFront : deux origines privées (OAC), en-têtes de sécurité | Accepté (modifié par ADR-0051) | Production (P4.2) |
| [ADR-0051](0051-waf-et-forfait-cloudfront-gratuit.md) | WAF et forfait CloudFront gratuit | Accepté (modifie ADR-0050) | Production (P4.3) |
| [ADR-0052](0052-journaux-json-natifs-sans-contenu-des-questions.md) | Journaux JSON natifs, sans contenu des questions | Accepté (précise ADR-0039, ADR-0047) | Production (P5.1) |
| [ADR-0053](0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md) | Observabilité : métriques métier tirées des journaux, alarmes, SNS, tableau de bord | Accepté (précise ADR-0031) | Production (P5.2) |
| [ADR-0054](0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md) | Coupe-circuit budgétaire : AWS Budgets Action qui refuse Bedrock | Accepté (précise ADR-0026), précisé par ADR-0100 | Production (P5.3) |
| [ADR-0055](0055-langfuse-en-production-traces-sans-contenu.md) | LangFuse en production : traces sans contenu | Accepté (précise ADR-0031) | Production (P5.4) |
| [ADR-0056](0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md) | CI : GitHub Actions par OIDC, deux rôles (plan et déploiement) | Accepté (précise ADR-0029) | Production (P6.1) |
| [ADR-0057](0057-ci-workflow-des-pull-requests-pre-commit-et-plan-par-couche.md) | CI : workflow des pull requests (pre-commit et plan par couche) | Accepté (précise ADR-0029, ADR-0056) | Production (P6.2) |
| [ADR-0058](0058-ci-deploiement-en-dev-gitops-garde-fou-qualite.md) | CI : déploiement en dev (GitOps, garde-fou qualité) | Accepté (précise ADR-0029, ADR-0045), précisé par ADR-0098 | Production (P6.3) |
| [ADR-0059](0059-dependances-a-jour-et-sures-dependabot-pip-audit.md) | Dépendances à jour et sûres (Dependabot, pip-audit) | Accepté (précise ADR-0045, ADR-0057, ADR-0058) | Production (P6.5) |
| [ADR-0060](0060-limite-de-permissions-des-roles-geres-par-la-ci.md) | Limite de permissions des rôles gérés par la CI | Accepté (précise ADR-0056) | Production (P7.1a) |
| [ADR-0061](0061-couche-de-compte-budget-et-coupe-circuit-pour-tous-les-environnements.md) | Couche de compte : budget et coupe-circuit pour tous les environnements | Accepté (précise ADR-0054, ADR-0027) | Production (P7.1b) |
| [ADR-0062](0062-identite-des-couches-verifiee-cle-d-etat-environnement-imports.md) | Identité des couches vérifiée (clé d'état, environnement, imports) | Accepté (précise ADR-0027, ADR-0028) | Production (P7.2a) |
| [ADR-0063](0063-modules-de-couche-et-contrats-ssm-factorises.md) | Modules de couche et contrats SSM factorisés | Accepté (précise ADR-0027) | Production (P7.2b) |
| [ADR-0064](0064-robustesse-de-l-api-delais-503-et-index-protege.md) | Robustesse de l'API : délais bornés, 503 classés, index protégé | Accepté (précise ADR-0039, ADR-0055) | Production (P7.3) |
| [ADR-0065](0065-versions-lambda-et-alias-live-evaluation-avant-bascule.md) | Versions Lambda et alias `live` : évaluer avant de servir | Accepté (précise ADR-0058), précisé par ADR-0098 | Production (P7.4) |
| [ADR-0066](0066-environnement-prod-cree-par-copie-des-racines-et-des-vecteurs.md) | Environnement prod créé par copie des racines et des vecteurs | Accepté (précise ADR-0028, ADR-0062, ADR-0063) | Production (P7.5a) |
| [ADR-0067](0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md) | Promotion en prod : déclenchement manuel depuis `main`, bascule si vert | Accepté (précise ADR-0029, ADR-0058, ADR-0065), précisé par ADR-0099 | Production (P7.5b) |
| [ADR-0068](0068-deployer-et-detruire-un-environnement-scripts-env.md) | Déployer et détruire un environnement (`scripts/env.sh`) | Accepté (précise ADR-0027, ADR-0063) | Production (P7) |
| [ADR-0069](0069-destruction-integrale-et-reconstruction-depuis-zero.md) | Destruction intégrale et reconstruction depuis zéro (`scripts/everything.sh`) | Accepté (précise ADR-0068) | Production (P7) |
| [ADR-0070](0070-migration-vers-amazon-bedrock-agentcore-cadrage.md) | Migration vers Amazon Bedrock AgentCore : cadrage | Accepté (remplace en partie ADR-0024 ; précise ADR-0055) | Migration AgentCore (P8.0) |
| [ADR-0071](0071-couche-absente-distinguee-d-une-erreur.md) | Une couche absente n'est pas une erreur | Accepté (précise ADR-0057, ADR-0068, ADR-0069) | Production (P7) |
| [ADR-0072](0072-lambda-d-outils-hors-de-l-agent.md) | Une Lambda d'outils hors de l'agent, en zip, sans LangChain | Accepté (précise ADR-0070 ; corrige en partie REL-F1) | Migration AgentCore (P8.1) |
| [ADR-0073](0073-interrupteur-du-deploiement-en-dev.md) | Un interrupteur pour le déploiement en dev (`DEV_DEPLOY_ENABLED`) | Accepté (précise ADR-0058, ADR-0068), précisé par ADR-0098 | Migration AgentCore (P8.1) |
| [ADR-0074](0074-gateway-agentcore-mcp-devant-les-outils.md) | Une Gateway AgentCore (MCP, SigV4) devant la Lambda d'outils | Accepté (précise ADR-0070, ADR-0072) | Migration AgentCore (P8.2) |
| [ADR-0075](0075-entree-de-la-gateway-reservee-au-runtime.md) | L'entrée de la Gateway réservée au Runtime (politique de ressource) | Accepté (précise ADR-0070, ADR-0074) | Migration AgentCore (P8.3) |
| [ADR-0076](0076-politiques-cedar-des-appels-d-outils.md) | Des politiques Cedar pour chaque appel d'outil (AgentCore Policy) | Accepté (précise ADR-0070, ADR-0074, ADR-0075) | Migration AgentCore (P8.4) |
| [ADR-0077](0077-redaction-des-politiques-en-langage-naturel.md) | La rédaction des politiques en langage naturel : un brouillon, pas une source | Accepté (précise ADR-0076) | Migration AgentCore (P8.4) |
| [ADR-0078](0078-outils-de-l-agent-decouverts-dans-la-gateway.md) | Les outils de l'agent, découverts dans la Gateway (client MCP maison) | Accepté (précise ADR-0070, ADR-0064, ADR-0076) | Migration AgentCore (P8.5a) |
| [ADR-0079](0079-contrat-http-du-runtime.md) | Le contrat HTTP du Runtime : le SDK bedrock-agentcore, un cœur commun avec la Lambda | Accepté (précise ADR-0070, ADR-0064, ADR-0078) | Migration AgentCore (P8.5b) |
| [ADR-0080](0080-l-agent-sur-agentcore-runtime.md) | L'agent sur AgentCore Runtime : dépôt, rôle, Runtime et endpoint « live » | Accepté (précise ADR-0070, ADR-0075, ADR-0076, ADR-0079) | Migration AgentCore (P8.5c) |
| [ADR-0081](0081-enveloppe-des-reponses-du-runtime.md) | Le Runtime répond toujours 200 : le vrai code dans une enveloppe | Accepté (remplace en partie ADR-0079) | Migration AgentCore (P8.6a) |
| [ADR-0082](0082-le-bff-devant-le-runtime.md) | Le BFF devant le Runtime : une Lambda mince, seul appelant accepté | Accepté (précise ADR-0070, ADR-0064, ADR-0081), précisé par ADR-0098 | Migration AgentCore (P8.6b) |
| [ADR-0083](0083-la-facade-publique-sur-agentcore.md) | La façade publique sur AgentCore : /api/* sert le BFF | Accepté (précise ADR-0082, ADR-0049, ADR-0051) | Migration AgentCore (P8.6c) |
| [ADR-0084](0084-memoire-courte-de-la-conversation.md) | La mémoire courte de la conversation : AgentCore Memory, une heure relue, 7 jours au plus | Accepté (précise ADR-0070, ADR-0083) | Migration AgentCore (P8.7) |
| [ADR-0085](0085-agentcore-observability.md) | AgentCore Observability : traces ADOT, Transaction Search, contenu masqué en prod | Accepté (précise ADR-0070, ADR-0080, ADR-0082, ADR-0083, ADR-0061) | Migration AgentCore (P8.8) |
| [ADR-0086](0086-agentcore-evaluations.md) | AgentCore Evaluations : juger l'agent sur ses traces | Accepté (précise ADR-0070, ADR-0058), seuils modifiés par ADR-0092 | Migration AgentCore (P8.9) |
| [ADR-0087](0087-securite-des-roles-et-des-conversations.md) | Sécurité AgentCore : Bedrock réservé aux rôles protégés, CI étendue, conversations hors de portée | Accepté (précise ADR-0060, ADR-0054, ADR-0075) | Migration AgentCore (P8.10) |
| [ADR-0088](0088-couche-absente-image-et-coupe-circuit-sans-role.md) | Couche absente : aussi quand l'image ou les rôles à protéger manquent | Accepté (précise ADR-0071) | Reconstruction (A1) |
| [ADR-0089](0089-retrait-de-l-ancienne-lambda-et-de-langfuse-en-production.md) | Retrait de l'ancienne Lambda d'agent et de LangFuse en production | Accepté (remplace ADR-0024 pour l'agent, ADR-0055) | Reconstruction (A2) |
| [ADR-0090](0090-cycle-de-vie-agentcore-et-gains-rapides-de-l-audit.md) | Cycle de vie compatible AgentCore, et quatre gains rapides de l'audit | Accepté (précise ADR-0068, ADR-0069, ADR-0085, ADR-0087) | Reconstruction (A3) |
| [ADR-0091](0091-serveurs-mcp-a-jour-et-documentation-langchain.md) | Serveurs MCP à jour (proxy AWS 2.0.0, Terraform 1.4.1) et documentation LangChain en MCP | Accepté (modifie ADR-0035, ADR-0040) | Reconstruction |
| [ADR-0092](0092-seuils-du-garde-fou-agentcore-recalibres.md) | Seuils du garde-fou AgentCore, recalibrés sur la première mesure de la dev | Accepté (modifie ADR-0086) | Reconstruction (B3) |
| [ADR-0093](0093-coupe-circuit-etendu-au-bff-et-anomalies-de-cout-du-projet.md) | Coupe-circuit étendu au BFF, et anomalies de coût du projet | Accepté (précise ADR-0054, ADR-0082, ADR-0087), précisé par ADR-0100 | Reconstruction (C1a) |
| [ADR-0094](0094-profils-d-inference-d-application-etiquetes.md) | Profils d'inférence d'application étiquetés, pour le coût de Bedrock | Accepté (précise ADR-0022, ADR-0037, ADR-0038, ADR-0093) | Reconstruction (C1b) |
| [ADR-0095](0095-alarmes-agentcore.md) | Alarmes AgentCore : Runtime, Gateway, mémoire, Cedar | Accepté (précise ADR-0053, ADR-0085) | Reconstruction (C1c) |
| [ADR-0096](0096-filtre-d-attaques-de-prompt-et-jeu-adversarial.md) | Filtre d'attaques de prompt (Bedrock Guardrails STANDARD, en détection), jeu adversarial et red team promptfoo | Accepté (précise ADR-0026, ADR-0082, ADR-0087, ADR-0093) | Reconstruction (C2) |
| [ADR-0097](0097-harness-des-agents-de-code.md) | Harness des agents de code : CLAUDE.md, garde-fou des commandes irréversibles, lint ruff, mesure de la recherche | Accepté (précise ADR-0040, ADR-0057, ADR-0068, ADR-0069) | Reconstruction |
| [ADR-0098](0098-ci-dev-agentcore-evaluation-du-candidat-avant-bascule.md) | CI dev sur AgentCore : évaluer la version candidate (endpoint DEFAULT) avant de basculer `live` | Accepté (précise ADR-0058, ADR-0065, ADR-0073, ADR-0082) | Reconstruction (C3) |
| [ADR-0099](0099-prod-agentcore-racines-et-promotion.md) | La prod sur AgentCore : racines et promotion manuelle (image servie en dev, AgentCore Evaluations, contrôle par le BFF, retour arrière) | Accepté (précise ADR-0067, ADR-0068, ADR-0085, ADR-0086, ADR-0098) | Reconstruction (C4) |
| [ADR-0100](0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md) | Coupe-circuit testé de bout en bout, et procédure de test (un changement par application) | Accepté (précise ADR-0054, ADR-0093) | Reconstruction (C1d) |
| [ADR-0101](0101-recherche-extraits-enrichis-reranker-ecarte.md) | Recherche : extraits enrichis adoptés (contexte pour le vecteur, texte exact pour l'agent), reranker écarté | Accepté (précise ADR-0023, ADR-0037, ADR-0097) | Reconstruction (E2) |
