# ADR-0045 — Image de la Lambda : ARM64, base figée, dépendances de production séparées

| Statut | Date | Phase |
|---|---|---|
| Accepté | 2026-10-19 | Production (P3.3) |

## Contexte

La Lambda est déployée en **image de conteneur** (ADR-0024) dans le dépôt `rag-api` (ADR-0044). Jusqu'ici, `pyproject.toml` déclarait **toutes** les bibliothèques comme dépendances : celles de la Lambda, mais aussi Chroma, Ollama, PyMuPDF, LangFuse et les outils du laboratoire (128 paquets au total). Une image plus grosse démarre plus lentement, coûte plus en stockage et expose plus de vulnérabilités.

## Décision

- **Dépendances séparées** dans `pyproject.toml` :
  - `dependencies` (production) : `langchain-aws`, `langchain-core`, `langgraph`, `pydantic-settings` → **49 paquets** ;
  - groupes uv : `local` (Chroma, Ollama, PyMuPDF), `lab` (scripts du laboratoire), `dev` (pytest), installés **par défaut en local** (`default-groups`), **jamais dans l'image** (`--no-default-groups`).
- **Base** : image officielle `public.ecr.aws/lambda/python:3.13` (émulateur Lambda intégré), **figée par empreinte** ; uv figé par empreinte également.
- **Architecture ARM64 (Graviton)** : ~20 % moins cher à durée égale, plus sobre en énergie, construction native sur le Mac (Apple Silicon).
- **Construction en deux étapes** : l'étape 1 installe les dépendances depuis `uv.lock` (versions exactes) ; l'image finale ne garde que la base, les dépendances et `src/rag_app` (sans uv).
- **`.dockerignore` en liste d'autorisation** : seuls `pyproject.toml`, `uv.lock` et `src/rag_app/` entrent dans le contexte de construction (jamais `.env`, `data/`, `chroma_db/`).
- **Étiquette = SHA du commit** (12 caractères), envoi par `scripts/push-image.sh`, qui refuse de construire si les fichiers de l'image ne sont pas commités et lit l'adresse du dépôt dans le contrat SSM.
- Image simple (`--provenance=false --sbom=false`) : un seul manifeste, format accepté par Lambda.

## Options écartées

| Option | Raison |
|---|---|
| Archive zip | Limite de 250 Mo décompressés, proche avec numpy et botocore ; pas d'essai local fidèle |
| x86_64 | ~20 % plus cher ; construction émulée (lente) sur le Mac |
| Image de base `python:3.13-slim` + client d'exécution Lambda | Plus de pièces à maintenir pour un gain de taille faible |
| Étiquette `latest` ou par date | Ne relie pas l'image au code (étiquettes immuables, ADR-0044) |
| Extras `[project.optional-dependencies]` pour Chroma/Ollama | Non installés par défaut par `uv run` : le laboratoire casserait sans option supplémentaire |

## Conséquences

- + Image de **256 Mo** compressés (174 Mo de dépendances) ; aucun paquet du laboratoire, aucun secret ni donnée
- + Testable en local à l'identique (émulateur Lambda) : santé, questions, refus, 400
- + Mises à jour de la base explicites (changer l'empreinte), automatisables en P6
- + Construction reproductible : même empreinte en local et dans ECR (`rag-api:ce74cf2fd7b9`, `sha256:a9e3b026…`)
- - Analyse à l'envoi : 12 vulnérabilités élevées (0 critique) dans les paquets système de la base AWS ; 0 dans les dépendances Python (`pip-audit`, l'analyse basique ECR ne couvrant pas Python)
- - Changer une dépendance de production impose `uv lock` puis une nouvelle image
- - L'empreinte figée ne reçoit plus seule les correctifs de sécurité de la base : la mettre à jour régulièrement

## Références

- APPRENTISSAGE.md §32 ; [Images de conteneur Lambda](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html) ; [uv et AWS Lambda](https://docs.astral.sh/uv/guides/integration/aws-lambda/)
