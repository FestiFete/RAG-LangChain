# ADR-0053 — Observabilité : métriques métier tirées des journaux, alarmes, SNS, tableau de bord

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0031) | 2026-10-19 | Production (P5.2) |

## Contexte

La démo doit signaler d'elle-même ses pannes, sa lenteur, les abus et la dérive des coûts (pilier Excellence opérationnelle), sans service tiers ni coût notable. Les journaux sont en JSON structuré depuis P5.1 (ADR-0052). Le gestionnaire **intercepte** les exceptions (réponse 500) : pour Lambda, ces invocations ont réussi, la métrique `Errors` ne les voit pas.

## Décision

Module `infra/modules/observability`, couche `infra/envs/dev/observability` (état `dev/observability/terraform.tfstate`), qui lit les contrats `api` et `edge` et publie `/rag/dev/observability/*` :

- **5 filtres de métriques** sur les journaux JSON (espace `RAG/rag-dev`) : `Questions`, `Refusals`, `InternalErrors`, `InputTokens`, `OutputTokens` ;
- **6 alarmes** : erreurs Lambda, erreurs internes (500), limitations (≥ 1 en 5 min) ; latence p95 > 2/3 du timeout (2 × 5 min) ; invocations > 300 par heure ; **coût Bedrock estimé** > 1 $ sur 24 h par calcul de métriques `(input × 1,10 + output × 5,50) / 10⁶` ;
- **SNS** `rag-dev-alerts` (publication autorisée à CloudWatch et Budgets pour ce compte), abonnement e-mail ; l'adresse est lue dans `/rag/shared/alert-email`, paramètre créé hors de Terraform (jamais dans le dépôt public), valeur sensible masquée dans le plan ;
- **tableau de bord** `rag-dev` : questions/refus/erreurs, coût estimé, latence p50/p95, Lambda, CloudFront et WAF (métriques en us-east-1), dernières erreurs (requête Logs Insights).

## Options écartées

| Option | Raison |
|---|---|
| Alarme sur `AWS/Lambda Errors` seulement | Ne voit pas les 500 interceptées par le gestionnaire |
| Métriques émises par le code (EMF, `PutMetricData`) | Les journaux JSON suffisent ; pas de dépendance ni d'appel réseau en plus |
| Sujet SNS chiffré par clé KMS dédiée | ~1 $/mois ; la clé gérée `aws/sns` est inutilisable par CloudWatch ; messages sans donnée sensible |
| Adresse e-mail dans `terraform.tfvars` | Publiée dans le dépôt public |
| Outil d'observabilité tiers | Coût, compte supplémentaire ; LangFuse couvre les traces applicatives (P5.4) |

## Conséquences

- + Validé par un **incident réel** dès le déploiement : blocage de Bedrock au niveau du compte → 3 réponses 500 → `rag-dev-internal-errors` en `ALARM` en quelques minutes, cause lisible dans les journaux (`errorType`, `errorMessage`)
- + Coût estimé ≤ 2 $/mois (6 alarmes, 5 métriques), couvert par l'offre gratuite permanente de CloudWatch (10 alarmes, 10 métriques)
- - Le coût estimé ne couvre que la génération (embeddings ~100× moins chers) et suppose les prix de Haiku 4.5 en eu-west-3
- - Pas d'alarme sur le WAF ni CloudFront (métriques en us-east-1) : visibles au tableau de bord seulement

## Références

- APPRENTISSAGE.md §41 ; [Filtres de métriques](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/MonitoringLogData.html) ; [Calcul de métriques](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/using-metric-math.html)
