# ADR-0031 — Observabilité : CloudWatch et LangFuse, secrets dans SSM Parameter Store

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Il faut savoir si le service fonctionne (infrastructure) et si les réponses sont bonnes (niveau LLM).

## Décision

**CloudWatch** (journaux structurés, métriques, alarmes) + **LangFuse Cloud** (traces LLM, scores) ; clés LangFuse en **SSM SecureString** (KMS) lues par la Lambda ; mention de confidentialité sur la page.

## Options écartées

| Option | Raison |
|---|---|
| CloudWatch seul | perte des traces d'agent lisibles |
| LangFuse seul | aucune alarme d'infrastructure |
| Secrets Manager | ≈ 0,40 €/secret/mois, rotation inutile ici |

## Conséquences

- + Complémentaires ; les questions réelles enrichiront le jeu de référence
- - Données des visiteurs chez un tiers (UE) : mention et masquage possible

## Références

- docs/roadmap-production.md P5
