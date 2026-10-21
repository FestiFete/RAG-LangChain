#!/usr/bin/env bash
# shellcheck disable=SC2016  # accents graves voulus : Markdown du récapitulatif et requête JMESPath
# Mise en service de la Lambda par alias (P7.4, ADR-0065) : publier une version candidate, la servir, revenir
# en arrière. L'alias « live » est celui de la Function URL : le déplacer change ce que voient les visiteurs,
# en quelques secondes, sans reconstruire ni redéployer.
#
#   scripts/lambda-release.sh candidate <env>             # publie la version candidate et affiche son numéro
#   scripts/lambda-release.sh promote   <env> <version>   # l'alias live pointe vers <version>
#   scripts/lambda-release.sh rollback  <env> <version>   # idem, pour revenir à une version précédente
#   scripts/lambda-release.sh status    <env>             # version servie et dernières versions publiées
set -euo pipefail

COMMAND="${1:?commande : candidate, promote, rollback ou status}"
ENVIRONMENT="${2:?environnement : dev ou prod}"
REGION="${AWS_REGION:-eu-west-3}"
ALIAS="live"
FUNCTION="$(aws ssm get-parameter --region "$REGION" --name "/rag/$ENVIRONMENT/api/function-name" \
  --query Parameter.Value --output text)"

served() {
  aws lambda get-alias --region "$REGION" --function-name "$FUNCTION" --name "$ALIAS" \
    --query FunctionVersion --output text
}

case "$COMMAND" in
  candidate)
    # Publie le code et la configuration actuels ; si rien n'a changé depuis la dernière version, Lambda
    # renvoie cette dernière version au lieu d'en créer une nouvelle : la commande peut être rejouée.
    aws lambda publish-version --region "$REGION" --function-name "$FUNCTION" \
      --description "candidate $(git rev-parse --short=12 HEAD 2>/dev/null || echo manuel)" \
      --query Version --output text
    ;;
  promote | rollback)
    VERSION="${3:?numéro de version}"
    [[ "$VERSION" =~ ^[0-9]+$ ]] || { echo "Version numérotée attendue (pas \$LATEST) : $VERSION" >&2; exit 1; }
    PREVIOUS="$(served)"
    aws lambda update-alias --region "$REGION" --function-name "$FUNCTION" --name "$ALIAS" \
      --function-version "$VERSION" >/dev/null
    echo "$FUNCTION:$ALIAS : version $PREVIOUS → $VERSION"
    echo "Retour arrière : scripts/lambda-release.sh rollback $ENVIRONMENT $PREVIOUS"
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
      printf '### Alias `%s`\n\nversion %s → **%s** ; retour arrière : `scripts/lambda-release.sh rollback %s %s`\n' \
        "$ALIAS" "$PREVIOUS" "$VERSION" "$ENVIRONMENT" "$PREVIOUS" >>"$GITHUB_STEP_SUMMARY"
    fi
    ;;
  status)
    echo "Servie par $ALIAS : $(served)"
    aws lambda list-versions-by-function --region "$REGION" --function-name "$FUNCTION" \
      --query 'Versions[?Version!=`$LATEST`].[Version,LastModified,Description]' --output text | tail -5
    ;;
  *)
    echo "Commande inconnue : $COMMAND" >&2
    exit 1
    ;;
esac
