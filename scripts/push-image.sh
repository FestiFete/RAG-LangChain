#!/usr/bin/env bash
# Construit l'image ARM64 de l'agent (AgentCore Runtime) et l'envoie dans ECR, étiquetée avec le SHA du commit
# (ADR-0045, ADR-0080 ; l'image de l'ancienne Lambda est retirée, ADR-0089).
#
#   AWS_PROFILE=rag-dev scripts/push-image.sh            # Dockerfile.runtime, dépôt rag-agent
#
# L'adresse du dépôt est lue dans le contrat SSM de la couche shared : rien n'est écrit en dur.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

DOCKERFILE=Dockerfile.runtime
REGISTRY=agent-registry

# Étiquette = SHA du commit : elle n'a de sens que si les fichiers de l'image sont commités.
IMAGE_FILES=("$DOCKERFILE" .dockerignore pyproject.toml uv.lock src/rag_app)
if [[ -n "$(git status --porcelain -- "${IMAGE_FILES[@]}")" ]]; then
  echo "Fichiers de l'image modifiés et non commités : commit d'abord (l'étiquette est le SHA du commit)." >&2
  exit 1
fi

REGION="${AWS_REGION:-eu-west-3}"
REPO_URL="$(aws ssm get-parameter --region "$REGION" --name "/rag/shared/$REGISTRY/repository-url" \
  --query Parameter.Value --output text)"
TAG="$(git rev-parse --short=12 HEAD)"

# Jeton ECR valable 12 h, transmis par l'entrée standard (jamais affiché ni écrit dans l'historique).
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${REPO_URL%%/*}"

# --provenance/--sbom=false : une image simple (un seul manifeste).
docker buildx build --platform linux/arm64 --provenance=false --sbom=false -f "$DOCKERFILE" -t "$REPO_URL:$TAG" --push .

aws ecr describe-images --region "$REGION" --repository-name "${REPO_URL##*/}" --image-ids imageTag="$TAG" \
  --query 'imageDetails[0].{Etiquette:imageTags[0],Empreinte:imageDigest,TailleOctets:to_string(imageSizeInBytes),Manifeste:imageManifestMediaType}' \
  --output table
echo "$REPO_URL:$TAG"
