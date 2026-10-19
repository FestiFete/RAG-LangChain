# syntax=docker/dockerfile:1
# Image de la Lambda (ADR-0045) : image officielle AWS Lambda Python 3.13, ARM64 (Graviton).
#
#   docker buildx build --platform linux/arm64 --provenance=false -t rag-api:local .
#
# Images de base figées par EMPREINTE (sha256) : une même construction donne toujours la même base.
# L'étiquette reste écrite pour la lisibilité ; c'est l'empreinte qui fait foi.
ARG LAMBDA_BASE=public.ecr.aws/lambda/python:3.13@sha256:d5d5c74e3639a01fac254c9334a60604aa50327aa122b3ec26151e055a06a6a0

FROM ghcr.io/astral-sh/uv:0.13.0@sha256:cdc6093146eb3ff6a40107b38f008b789e050e77ad87865e381d9917da55a168 AS uv

# --- Étape 1 : installer les dépendances de PRODUCTION (et elles seules) ---------------------------
FROM ${LAMBDA_BASE} AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_NO_INSTALLER_METADATA=1 \
    UV_LINK_MODE=copy

# uv.lock fixe la version EXACTE de chaque paquet : l'image contient ce qui a été testé en local.
# --no-default-groups : ni Chroma, ni Ollama, ni le laboratoire, ni pytest.
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv export --frozen --no-default-groups --no-emit-project -o /tmp/requirements.txt && \
    uv pip install --no-cache -r /tmp/requirements.txt --target "${LAMBDA_TASK_ROOT}"

# --- Étape 2 : l'image finale = base + dépendances + code, sans uv ni fichiers de construction ----
FROM ${LAMBDA_BASE}

COPY --from=builder ${LAMBDA_TASK_ROOT} ${LAMBDA_TASK_ROOT}
COPY src/rag_app ${LAMBDA_TASK_ROOT}/rag_app
# /var/task est en lecture seule dans Lambda : on compile le code à la construction.
RUN python -m compileall -q "${LAMBDA_TASK_ROOT}/rag_app"

CMD ["rag_app.handler.handler"]
