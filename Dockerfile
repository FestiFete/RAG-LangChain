# syntax=docker/dockerfile:1
# Image de la Lambda (ADR-0045) : image officielle AWS Lambda Python 3.13, ARM64 (Graviton).
#
#   docker buildx build --platform linux/arm64 --provenance=false -t rag-api:local .
#
# Images de base figées par EMPREINTE (sha256) : une même construction donne toujours la même base.
# L'étiquette reste écrite pour la lisibilité ; c'est l'empreinte qui fait foi. L'empreinte est écrite dans
# chaque FROM (pas dans un ARG) : checkov et les outils de mise à jour (Dependabot) la lisent.
#
# checkov:skip=CKV_DOCKER_2:Lambda n'utilise pas HEALTHCHECK ; le service gère le cycle de vie des environnements.
# checkov:skip=CKV_DOCKER_3:Lambda exécute toujours le code avec un utilisateur non privilégié, quel que soit USER.

FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

# --- Étape 1 : installer les dépendances de PRODUCTION (et elles seules) ---------------------------
FROM public.ecr.aws/lambda/python:3.13@sha256:5e8b82c63368950da6e471a9e2bda8c88b4a949059190cfafdd0036160f4b978 AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_NO_INSTALLER_METADATA=1 \
    UV_LINK_MODE=copy

# uv.lock fixe la version EXACTE de chaque paquet : l'image contient ce qui a été testé en local.
# --no-default-groups : ni Chroma, ni Ollama, ni le laboratoire, ni pytest ; --group langfuse : le traçage (ADR-0055),
# hors des dépendances communes depuis P8.8 (incompatible avec ADOT, ADR-0085).
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv export --frozen --no-default-groups --group langfuse --no-emit-project -o /tmp/requirements.txt && \
    uv pip install --no-cache -r /tmp/requirements.txt --target "${LAMBDA_TASK_ROOT}"

# --- Étape 2 : l'image finale = base + dépendances + code, sans uv ni fichiers de construction ----
FROM public.ecr.aws/lambda/python:3.13@sha256:5e8b82c63368950da6e471a9e2bda8c88b4a949059190cfafdd0036160f4b978

COPY --from=builder ${LAMBDA_TASK_ROOT} ${LAMBDA_TASK_ROOT}
COPY src/rag_app ${LAMBDA_TASK_ROOT}/rag_app
# /var/task est en lecture seule dans Lambda : on compile le code à la construction.
RUN python -m compileall -q "${LAMBDA_TASK_ROOT}/rag_app"

CMD ["rag_app.handler.handler"]
