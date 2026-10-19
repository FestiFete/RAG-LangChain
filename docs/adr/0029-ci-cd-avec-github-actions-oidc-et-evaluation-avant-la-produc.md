# ADR-0029 — CI/CD avec GitHub Actions, OIDC et évaluation avant la production

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production |

## Contexte

Les déploiements doivent être automatisés, traçables et réversibles, sans clé AWS permanente.

## Décision

**GitHub Actions** avec **OIDC** (identifiants temporaires limités à un rôle) : PR → contrôles + `terraform plan` ; `main` → image, déploiement dev, **évaluation `experiment.py` comme garde-fou qualité** ; prod après validation manuelle. Dépôt : `FestiFete/RAG-LangChain`.

## Options écartées

| Option | Raison |
|---|---|
| CodePipeline/CodeBuild | plus verbeux, quelques euros par mois |
| Déploiement manuel | aucune traçabilité, identifiants sur le poste |

## Conséquences

- + LLMOps : une régression de qualité bloque le déploiement
- - Code hébergé chez GitHub (dépôt privé ou public selon le choix du propriétaire)

## Références

- docs/roadmap-production.md P6
