# ADR-0052 — Journaux JSON natifs, sans contenu des questions

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0039, ADR-0047) | 2026-10-19 | Production (P5.1) |

## Contexte

Les journaux de la Lambda étaient au format texte avec un JSON incrusté (`[INFO] <date> <id> {"event": …}`) : Logs Insights ne découvrait pas les champs (il fallait `parse`), ce qui gêne les alarmes et le tableau de bord (P5.2). En préparant le passage au JSON, deux constats :
1. au niveau INFO, les **bibliothèques tierces** (`langchain_aws`, `botocore`) journalisent les métadonnées de chaque appel : bruit facturé à l'ingestion ;
2. le champ `tool_calls` contenait `search_constitution({'query': '<question>'})` : le premier appel d'outil reprend **le texte de la question**. Les journaux contenaient donc le contenu des questions depuis P1.4, contrairement à la mention de confidentialité de la page (ADR-0049). Le test existant ne le voyait pas (sa question passait par `get_article`).

## Décision

- Lambda : `log_format = "JSON"`, `application_log_level = "INFO"`, `system_log_level = "INFO"`.
- Code : `logger.info("<événement>", extra={...})` : les champs deviennent des clés de **premier niveau** de l'objet JSON ; `JsonFormatter` produit le même format en local.
- Journalisés : `request_id`, `latency_ms`, `question_chars` (longueur), `tools` (**noms seulement**), `refused`, `input_tokens`, `output_tokens` ; jamais la question ni les arguments d'outils.
- Bibliothèques tierces (`langchain_aws`, `botocore`, `boto3`, `urllib3`, `httpx`) au niveau WARNING.
- Test de non-régression : deux questions (via `get_article` et via `search_constitution`) contenant un marqueur ; le marqueur ne doit apparaître dans aucun journal.

## Options écartées

| Option | Raison |
|---|---|
| Rester en texte + `parse` | Requêtes fragiles ; pas de filtrage par niveau par Lambda |
| JSON écrit à la main (`json.dumps`) dans le message | Lambda l'encapsulerait dans `message` (double encodage) |
| Powertools for AWS Lambda | Dépendance supplémentaire pour un besoin couvert par `logging` |
| Hacher la question pour la corréler | Inutile ici ; une empreinte de texte court reste devinable |

## Conséquences

- + Requêtes directes : `filter message = "answered" | stats avg(latency_ms), sum(input_tokens)…`
- + Événements plateforme structurés (`platform.report` : `record.metrics.durationMs`, `initDurationMs`, `maxMemoryUsedMB`)
- + Vérifié en production : aucune occurrence du texte des questions de test dans les journaux
- - Les requêtes Logs Insights de P3.5 (`@type = "REPORT"`, `parse`) ne s'appliquent plus aux nouveaux journaux
- - Les journaux antérieurs (questions de test uniquement) restent jusqu'à expiration (30 jours)

## Références

- APPRENTISSAGE.md §40 ; [Journaux JSON Python dans Lambda](https://docs.aws.amazon.com/lambda/latest/dg/python-logging.html)
