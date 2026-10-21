# ADR-0058 — CI : déploiement en dev (GitOps, garde-fou qualité)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0029, ADR-0045) | 2026-10-20 | Production (P6.3) |

## Contexte

Le workflow des PR (ADR-0057) montre le plan ; il faut maintenant **appliquer** après la fusion, puis vérifier la qualité de ce qui est déployé. L'ADR-0029 prévoyait « `main` → dev → prod » ; le dépôt a une branche d'intégration `develop`. L'image est désignée par `image_tag` (SHA d'un commit) dans `infra/envs/dev/app/terraform.tfvars` (ADR-0045). `evaluate.py lambda` mesure la Lambda déployée sans juge LLM (mots-clés, pages), mais n'échouait jamais. Bedrock est suspendu sur le compte depuis le 2026-10-19.

## Décision

Workflow `.github/workflows/deploy-dev.yml`, déclenché par un **push sur `develop`** (et à la main) ; `develop` = dev, `main` = prod (P6.4/P7) :

- **environnement GitHub `dev`**, réservé à la branche `develop` : seul endroit d'où le rôle `github-rag-ci-deploy` peut être endossé (ADR-0056). Pas d'approbation manuelle en dev : la relecture a lieu sur la PR ;
- **GitOps** : la CI lit `image_tag` dans `terraform.tfvars`, construit l'image **de ce commit** (`git worktree`) si elle manque dans ECR, sur un runner **ARM natif** (`ubuntu-24.04-arm`), puis applique. Le dépôt dit toujours ce qui tourne ; revenir en arrière = un commit ;
- **`scripts/apply-layer.sh`** : plan enregistré, puis application de **ce** plan ; couches dans l'ordre des contrats SSM, **data → app → edge** ; invalidation du cache CloudFront si edge a changé ;
- **garde-fou qualité** : `evaluate.py lambda --gate` sort en erreur si une réponse échoue ou si un score passe sous son seuil (recherche ≥ 90 %, mots-clés ≥ 85 %, citations ≥ 90 % ; mesure de référence : 100 % partout). Il ne défait pas le déploiement en dev : il **bloque la promotion en prod** (P6.4) ;
- `concurrency` sans annulation : un apply n'est jamais interrompu ; un commit de **documentation seule** (`*.md`, `docs/`) ne déclenche pas de déploiement ;
- **observability exclue** tant que le test du coupe-circuit est en cours (budget à 0,01 $) ; ajoutée ensuite (une étape).

## Options écartées

| Option | Raison |
|---|---|
| Déployer depuis `main` (lettre de l'ADR-0029) | `develop` resterait sans environnement ; `main` est réservée à la prod |
| Construire HEAD à chaque push (`-var image_tag=…`) | `terraform.tfvars` ne dirait plus ce qui tourne ; les plans des PR afficheraient un écart permanent |
| Construction sous émulation (QEMU sur runner x86) | Plusieurs fois plus lente ; le runner ARM est disponible pour les dépôts privés (minutes gratuites) |
| Approbation manuelle en dev | Ralentit sans gain : la PR est déjà relue ; réservée à la prod |
| `experiment.py` (LangFuse, juge LLM) comme garde-fou | Dépend d'Ollama et de LangFuse ; `evaluate.py lambda` est déterministe et suffit à détecter une régression |
| Retour arrière automatique si le garde-fou échoue | En dev, garder l'état fautif aide au diagnostic ; la prod est protégée par la promotion |

## Conséquences

- + Une fusion dans `develop` déploie en dev, traçable dans GitHub (environnement `dev`, récapitulatif des plans et de l'évaluation)
- + Aucune clé AWS ; le rôle de déploiement n'est utilisable que depuis `develop`
- - Tant que Bedrock est suspendu, le garde-fou échoue (14/14 réponses HTTP 500, vérifié au poste) : le workflow est rouge, comme il se doit
- - Une image expirée d'ECR (règle : 10 images gardées) serait reconstruite depuis son commit, à condition que celui-ci existe encore
- - Les seuils sont fixés à la main ; à revoir si le jeu de questions grandit

## Références

- APPRENTISSAGE.md §47 ; [Environnements GitHub](https://docs.github.com/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) ; [runners hébergés](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
