# ADR-0099 — La prod sur AgentCore : racines et promotion manuelle

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0067, ADR-0068, ADR-0085, ADR-0086, ADR-0098) | 2026-12-01 | Reconstruction (C4) |

## Contexte

La prod n'a que trois racines, `data`, `edge` et `observability`, et aucune n'est déployée : aucun paramètre `/rag/prod/*` n'existe au 2026-12-01. Les briques AgentCore (`tools`, `gateway`, `agent`, `bff`) n'existent qu'en dev. L'ancien `deploy-prod` (ADR-0067) promouvait la Lambda d'agent, retirée par ADR-0089.

Plusieurs contraintes sont déjà fixées :
- **Q2** : la dev d'abord, puis la prod.
- **Q11** : `deploy-prod` est lancé à la main depuis `main`.
- **Q12** : AgentCore Evaluations s'ajoute pour chaque release prod.
- **ADR-0085 et ADR-0086** : les traces de prod sont masquées, donc les juges n'y lisent que « REDACTED ».
- **ADR-0098** : en prod, le BFF reste le seul appelant du Runtime.

## Décision

**1. Quatre racines prod**, `infra/envs/prod/{tools,gateway,agent,bff}`. Ce sont les mêmes modules de couche que la dev ; seules l'identité et les valeurs changent :

| Couche | Valeur prod | Dev, pour comparer |
|---|---|---|
| `tools` | `reserved_concurrency = 4` | 2 |
| `gateway` | pas de rôle testeur (`tester_permission_set` nul) | `AdministratorAccess` |
| `agent` | `trace_content = false`, `candidate_invoker_role_names = []`, `image_tag` = l'image servie en dev | contenu gardé, CI appelante |
| `bff` | `reserved_concurrency = 2` (Q13), guardrail STANDARD seul, en détection | 1, CLASSIC et STANDARD |

Les plans de PR couvrent ces racines. Tant que `prod/data` n'est pas déployée, elles sont marquées « absentes » (code 3, ADR-0071).

**2. `.github/workflows/deploy-prod.yml`**, lancé à la main sur `main`, dans l'environnement GitHub `prod` :

1. **L'image est celle que la dev sert.** L'empreinte ECR de `image_tag` doit être identique à celle de la version que `live` sert en dev. L'image a donc déjà passé l'évaluation du candidat avant sa bascule en dev (ADR-0098).
2. **AgentCore Evaluations sur la dev**, sur la même image (`evaluate_agentcore.py dev --gate`) : en dev, les juges lisent le contenu.
3. **Couches prod** dans l'ordre `data → tools → gateway → agent → bff → edge → observability`, avec `live` figé sur la version servie.
4. **Bascule** de `live` sur la dernière version.
5. **Contrôle par le BFF de prod**, à travers HTTPS et IAM, avec le filtre, comme un visiteur : `evaluate.py deployed --gate` et `evaluate_adversarial.py dev --gate` avec `RAG_ENV=prod`.
6. **Contrôle rouge** : `live` revient à la version précédente et le job échoue.

**3. `account` reste manuel** (ADR-0097). Après le premier déploiement de la prod, le récapitulatif rappelle de l'appliquer, pour que le coupe-circuit protège les rôles `rag-prod-*`.

## Options écartées

| Option | Raison |
|---|---|
| Évaluer le candidat de prod avant la bascule, comme en dev | Il faudrait un second appelant du Runtime en prod : l'utilisateur l'a refusé (ADR-0098) |
| AgentCore Evaluations sur la prod | Traces masquées : les juges ne liraient que « REDACTED » (ADR-0086) |
| Construire l'image dans `deploy-prod` | Ce ne serait plus l'image évaluée en dev : étiquettes immuables, une seule construction (ADR-0067) |
| Appliquer `account` dans `deploy-prod` | `account` est commune aux deux environnements et reste manuelle (CLAUDE.md, ADR-0097) |
| Concurrence de la dev en prod (BFF 1, outils 2) | Q13 : 2 questions à la fois en prod ; les outils suivent |

## Conséquences

- \+ Une release prod ne promeut qu'une image **déjà servie et évaluée en dev**, puis jugée par AgentCore Evaluations.
- \+ Le retour arrière est automatique si le contrôle de prod est rouge.
- \- La nouvelle version est servie en prod pendant le contrôle (environ 5 minutes) avant un éventuel retour arrière. C'est le prix d'un seul appelant en prod.
- \- Un premier déploiement rouge n'a pas de version précédente : il faut le corriger à la main, ce que le récapitulatif signale.
- \- Coût d'une release : AgentCore Evaluations (environ 0,14 $), plus 50 questions en prod (environ 0,15 $).

## Références

- ADR-0067 (promotion manuelle), ADR-0068 (ordre des couches), ADR-0071 (couche absente), ADR-0085 et ADR-0086 (traces masquées, juges), ADR-0098 (CI dev, candidat)
- `.github/workflows/deploy-prod.yml`, `infra/envs/prod/`
