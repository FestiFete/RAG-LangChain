#!/usr/bin/env bash
# Invalide le cache CloudFront de la page après un déploiement de web/ (ADR-0051).
# La page est mise en cache 24 h (politique gérée Managed-CachingOptimized) : sans invalidation, les visiteurs
# verraient l'ancienne version jusqu'à expiration.
#
#   AWS_PROFILE=rag-dev scripts/invalidate-web.sh [dev]
set -euo pipefail
ENVIRONMENT="${1:-dev}"
REGION="${AWS_REGION:-eu-west-3}"
DISTRIBUTION_ID="$(aws ssm get-parameter --region "$REGION" --name "/rag/$ENVIRONMENT/edge/distribution-id" \
  --query Parameter.Value --output text)"
INVALIDATION_ID="$(aws cloudfront create-invalidation --distribution-id "$DISTRIBUTION_ID" --paths "/*" \
  --query Invalidation.Id --output text)"
echo "Invalidation ${INVALIDATION_ID} en cours sur ${DISTRIBUTION_ID}…"
aws cloudfront wait invalidation-completed --distribution-id "$DISTRIBUTION_ID" --id "$INVALIDATION_ID"
echo "Terminée : la nouvelle version de la page est servie."
