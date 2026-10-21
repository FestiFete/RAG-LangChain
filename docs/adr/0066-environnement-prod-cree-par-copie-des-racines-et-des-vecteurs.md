# ADR-0066 — Environnement prod créé par copie des racines et des vecteurs

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0028, ADR-0062, ADR-0063) | 2026-10-21 | Production (P7.5a) |

## Contexte

Décisions de P7 : la prod a ses propres dossiers `infra/envs/prod/*` ; ses vecteurs sont copiés depuis dev, puisque Bedrock est suspendu et que la ré-indexation est donc impossible ; la première application est faite à la main, puis la CI prend le relais. Les briques P7.1 à P7.4 ont rendu cette copie sûre et légère : identité vérifiée (ADR-0062), racines réduites aux valeurs (ADR-0063).

## Décision

- **Racines prod recopiées** depuis dev. Le contrôle d'identité refuse la copie brute ; une fois l'identité corrigée, la différence avec dev se limite à la clé d'état, à `environment = "prod"` et à **2 exécutions réservées** (au lieu de 1).
- **Même image qu'en dev** (`image_tag = "5aebb2f0027e"`, même empreinte `c9770f7c…`) : on promeut une image évaluée, on ne la reconstruit pas (ADR-0044).
- **Vecteurs copiés** par `scripts/copy_vectors.py`, en miroir idempotent. Le script vérifie d'abord, dans les contrats, que les deux index sont construits pour le même modèle et la même dimension.
- **Clés LangFuse de prod** dans `/rag/prod/langfuse/*`, dans le même projet LangFuse. Les traces sont séparées par l'environnement `prod`.
- **Couches communes** :
  - `shared` : le rôle de déploiement est endossable depuis l'environnement GitHub `prod` ;
  - `account` : le coupe-circuit protège `rag-dev-api` **et** `rag-prod-api`.
- **Ordre de création** imposé par les contrats : shared → data → copie des vecteurs → clés → app → edge → observability → account.
- Les couches prod sont dans la matrice des plans de PR.

## Options écartées

| Option | Raison |
|---|---|
| Ré-indexer la prod depuis le PDF | Impossible tant que Bedrock est suspendu ; la copie donne le même index (vérifié bit à bit) |
| Partager l'index de dev | Une ré-indexation en dev toucherait la prod |
| Reconstruire l'image pour la prod | Ce qui tournerait en prod ne serait pas ce qui a été évalué en dev |
| Un rôle de déploiement par environnement | Isolement plus fort (SEC-F4), mais PowerUserAccess ne se restreint pas proprement par environnement ; atténué par l'approbation obligatoire sur l'environnement GitHub `prod` (P7.5b) |

## Conséquences

- + Prod en ligne (`https://d25h0e0qvberux.cloudfront.net`) : page 200, API 503 « en pause » tant que Bedrock est suspendu, Function URL appelée en direct : 403
- + Forfait CloudFront gratuit **accepté par l'API** cette fois (en P4.3, il avait fallu passer par la console et importer)
- + 146 vecteurs identiques à dev (clés, vecteurs, métadonnées) ; copie rejouable sans effet
- - Un emballement de dev peut déclencher le coupe-circuit pour la prod aussi : c'est voulu, le budget est celui du compte (ADR-0061)
- - Le rôle de déploiement peut agir sur les deux environnements ; seule l'approbation de l'environnement `prod` les sépare (risque résiduel, SEC-F4)

## Références

- APPRENTISSAGE.md §57 ; ADR-0028, ADR-0044, ADR-0061, ADR-0062, ADR-0063
