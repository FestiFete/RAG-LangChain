# ADR-0098 — CI dev sur AgentCore : évaluer la version candidate avant de basculer « live »

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0058, ADR-0065, ADR-0073, ADR-0082 et l'invariant 3 de CLAUDE.md) | 2026-12-01 | Reconstruction (C3) |

## Contexte

L'ancienne CI (ADR-0058, ADR-0065) déployait la Lambda d'agent. Elle publiait une version candidate, l'évaluait par son numéro, puis déplaçait l'alias `live`. Elle a été retirée avec cette Lambda (ADR-0089). Depuis la migration sur AgentCore, la dev ne se déploie qu'à la main, et `DEV_DEPLOY_ENABLED` vaut `false`.

La décision Q11 demande une CI qui suive cet enchaînement : images, couches, **endpoint candidat évalué**, puis bascule de `live`. La décision Q12 précise la porte de chaque déploiement : le garde-fou de référence (14 questions) et le jeu adversarial (ADR-0096).

Sur AgentCore, chaque modification du Runtime crée une version immuable :
- l'endpoint `DEFAULT` suit toujours la dernière version ;
- l'endpoint `live` désigne une version précise (`endpoint_version`, ADR-0080).

La politique de ressource du Runtime refuse tout appelant autre que le BFF, administrateur compris (ADR-0082, invariant 3 de CLAUDE.md). Personne ne peut donc interroger la version candidate avant qu'elle ne soit servie.

Les couches dev ne présentaient aucun écart au moment de la décision (plans « No changes », 2026-12-01).

## Décision

**1. Un seul appelant de plus, en dev seulement.** La variable `candidate_invoker_role_names` de la couche `agent` vaut `["github-rag-ci-deploy"]` en dev. Ce rôle rejoint le BFF dans la condition `ArnNotEquals` de la politique de ressource. Une validation de la couche interdit toute valeur hors de la dev : **en prod, le BFF reste le seul appelant**.

**2. Le workflow `.github/workflows/deploy-dev.yml`**, à chaque push sur `develop` (hors documentation), ou à la main :

| Job | Ce qu'il fait |
|---|---|
| `image` | Construit dans ECR les images manquantes : celle que désigne `image_tag`, et celle du commit poussé s'il modifie l'image |
| `deploy` | Relève la version servie par `live`, puis applique `data → tools → gateway → agent → bff → edge → observability`. La couche `agent` est appliquée avec `TF_VAR_endpoint_version` = cette version : `live` ne bouge pas, et la nouvelle version n'est joignable que par `DEFAULT` |
| `evaluate` | `RAG_EVAL_QUALIFIER=DEFAULT` : `evaluate.py deployed --gate` et `evaluate_adversarial.py dev --gate` appellent **directement le Runtime** sur `DEFAULT`, sans passer par le BFF. Les deux portes tournent, puis le verdict tombe |
| `promote` | Seulement si les deux portes sont vertes : réapplique `agent` sans `endpoint_version`, et `live` suit la dernière version |

Si une porte est rouge, le job échoue et **`live` garde la version précédente**. C'est plus strict que l'ancienne CI, qui servait le candidat en dev même en échec (ADR-0065). Le Runtime est ici le seul composant versionné à évaluer, et un candidat rouge n'a aucune raison d'être servi.

**3. `account`, `shared` et `bootstrap` restent manuels** (CLAUDE.md, ADR-0097). L'interrupteur `DEV_DEPLOY_ENABLED` (ADR-0073) est conservé et passe à `true`.

**4. Les scripts** : `call_api.py` (utilisé par `evaluate.py`) et `scripts/evaluate_adversarial.py` lisent `RAG_EVAL_QUALIFIER`. S'il est défini, ils invoquent le Runtime sur cet endpoint, dans une session neuve, et rendent l'enveloppe comme le ferait le BFF (ADR-0081).

## Options écartées

| Option | Raison |
|---|---|
| Un second BFF « candidat », réservé à la CI | L'invariant « seuls des BFF appellent le Runtime » reste entier, mais il faut une fonction, un rôle et un contrat de plus pour un seul usage |
| Évaluer après la bascule, revenir en arrière si rouge | Aucun changement de sécurité, mais une version non évaluée est servie quelques minutes |
| Autoriser aussi l'administrateur (SSO) | L'administrateur n'a pas à appeler l'agent en dehors de la page ; un rôle de plus élargirait la surface sans besoin |
| Servir le candidat en dev même s'il est rouge (comme ADR-0065) | Le visiteur de la dev verrait une régression connue ; `live` garde simplement la version précédente |

## Conséquences

- \+ Chaque fusion dans `develop` déploie la dev **et** prouve la nouvelle version avant de la servir : retour au GitOps de P6.3, sur AgentCore.
- \+ Le retour arrière est le même qu'à la main : `endpoint_version`.
- \- **L'invariant 3 est assoupli en dev** : un rôle de la CI peut appeler le Runtime sans passer par le BFF, donc sans le filtre d'attaques de prompt (resté en détection, ADR-0096). Ses appels restent signés, journalisés par CloudTrail, et le rôle n'est endossable que depuis l'environnement GitHub `dev` (branche `develop`).
- \- Seul le Runtime est évalué avant d'être servi. Une modification du BFF, des outils ou de la Gateway est appliquée directement. Les outils et la Gateway sont toutefois évalués par le candidat, qui les appelle.
- \- Coût d'environ 0,15 $ par déploiement : 14 questions de référence et 36 cas adversariaux.
- \- Le coupe-circuit coupe le Runtime pour Bedrock : un candidat évalué pendant une pause échoue, et `live` ne bouge pas. C'est le comportement voulu.

## Références

- ADR-0058 (GitOps en dev), ADR-0065 (évaluer avant de servir), ADR-0073 (interrupteur), ADR-0080 (versions et endpoints du Runtime), ADR-0082 (le BFF, seul appelant), ADR-0096 (jeu adversarial)
- [Versions et endpoints d'AgentCore Runtime](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html)
- `.github/workflows/deploy-dev.yml`, `infra/layers/agent/main.tf` (`candidate_invoker_role_names`)
