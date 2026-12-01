# ADR-0073 — Un interrupteur pour le déploiement en dev

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0058, ADR-0068) | 2026-10-22 | Migration AgentCore (P8.1) |

## Contexte

`deploy-dev` applique `data → app → edge` à **chaque** fusion dans develop (GitOps, ADR-0058). C'est voulu quand dev doit refléter develop. Mais depuis la suspension de Bedrock (2026-10-19), dev est détruit pour couper les coûts, et le travail porte sur P8, qui n'a besoin que de `data` et `tools`.

Constaté le 2026-10-22 : la fusion de la PR #24 a **recréé** `dev/app` et `dev/edge`, dont le WAF (environ 5 $/mois, plus 1 $ par règle), puis a échoué au garde-fou qualité, faute de Bedrock. La fusion suivante (#25, une mise à jour de `pypdf`) a relancé le même déploiement. Détruire dev ne sert à rien si chaque fusion le reconstruit.

## Décision

- **Variable de dépôt `DEV_DEPLOY_ENABLED`**. À `false`, un push sur develop ne lance que le job « Déploiement suspendu », qui l'explique dans le récapitulatif ; `image`, puis `deploy` et `evaluate` (qui en dépendent), sont ignorés.
- **Absente ou toute autre valeur : GitOps actif**. Il faut couper volontairement. Le comportement par défaut ne change donc pas.
- **Un lancement manuel (`workflow_dispatch`) passe toujours** : c'est une intention explicite, par exemple quand Bedrock sera rétabli.

```bash
gh variable set DEV_DEPLOY_ENABLED --body false   # suspendre
gh variable set DEV_DEPLOY_ENABLED --body true    # reprendre, puis : gh workflow run deploy-dev.yml --ref develop
```

## Options écartées

| Option | Raison |
|---|---|
| Désactiver le workflow (`gh workflow disable`) | Invisible dans le dépôt et dans les exécutions ; bloque aussi le lancement manuel |
| Retirer temporairement le déclencheur `push` | Une PR pour couper, une autre pour rétablir ; facile à oublier |
| Ne déployer que les couches déjà présentes | Le plan ne sait pas distinguer « détruite exprès » de « jamais déployée » ; la règle deviendrait implicite |
| Interrupteur dans `deploy-prod` | La prod se déploie déjà à la main (ADR-0067) |

## Conséquences

- + `env.sh down dev` (ou la destruction de `app` et `edge`) **reste** détruit tant que l'interrupteur est coupé.
- + La suspension est visible : chaque push laisse une exécution « ⏸️ Déploiement suspendu ».
- − Tant qu'il est coupé, develop et dev divergent : au rétablissement, relancer `deploy-dev` à la main.
- − La variable vit dans les réglages du dépôt, pas dans le code : ce document et le récapitulatif en gardent la trace.
