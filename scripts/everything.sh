#!/usr/bin/env bash
# Tout détruire, ou tout reconstruire depuis zéro (ADR-0069) — compte compris : environnements, données, images,
# OIDC, budget et bucket d'état. Pour ne laisser AUCUN coût du projet.
#
#   scripts/everything.sh inventory                    # ce qui existe encore (projet et compte)
#   scripts/everything.sh down [--purge-parameters]    # sauvegarde des vecteurs, puis destruction intégrale
#   scripts/everything.sh up   <sauvegarde.json>       # reconstruction depuis zéro, vecteurs restaurés
#
# À lancer avec une identité administrateur (AWS_PROFILE=rag-dev, session SSO active) et, pour « up », Docker.
#
# Conservé par « down » (gratuit, nécessaire pour reconstruire) : le paramètre SSM créé hors Terraform
# (/rag/shared/alert-email), sauf avec --purge-parameters. Hors du projet : les clés KMS d'IAM Identity Center
# (voir la fin de « down »).
#
# Les vecteurs se recalculent avec Bedrock (appels facturés, et impossible pendant la suspension du 2026-10-19 au
# 2026-11) : « down » les SAUVEGARDE d'abord dans backups/ (hors dépôt) et s'arrête si la sauvegarde échoue.
# Garder ce fichier : « up » restaure les vecteurs à l'identique, sans appel à Bedrock.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"

ACTION="${1:-}"
REGION="${AWS_REGION:-eu-west-3}"
PURGE=false
[[ "${2:-}" == "--purge-parameters" ]] && PURGE=true
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
# Paramètre absent → chaîne vide, SANS échec : avec set -e, « x="$(param …)" » arrêterait le script (code 254).
param() { aws ssm get-parameter --region "$REGION" --name "$1" --query Parameter.Value --output text 2>/dev/null || true; }
usage() { sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[[ "$ACTION" =~ ^(inventory|down|up)$ ]] || usage

ACCOUNT="$(aws sts get-caller-identity --query Account --output text 2>/dev/null)" \
  || { echo "Session AWS absente ou expirée : aws sso login --profile rag-dev" >&2; exit 1; }
STATE_BUCKET="rag-tfstate-$ACCOUNT-$REGION"

bucket_exists() { aws s3api head-bucket --bucket "$1" >/dev/null 2>&1; }

# Plan enregistré puis application de CE plan (confirmation globale déjà donnée).
tf() {  # tf <dossier> <plan|destroy>
  local dir="$1" mode="$2" plan out code
  plan="$WORK/${1//\//-}.tfplan"
  out="$plan.txt"
  terraform -chdir="$dir" init -input=false -no-color >/dev/null
  set +e
  if [[ "$mode" == destroy ]]; then
    terraform -chdir="$dir" plan -destroy -input=false -no-color -detailed-exitcode -out="$plan" >"$out" 2>&1
  else
    terraform -chdir="$dir" plan -input=false -no-color -detailed-exitcode -out="$plan" >"$out" 2>&1
  fi
  code=$?
  set -e
  [[ $code -eq 1 ]] && { cat "$out" >&2; echo "❌ $dir : plan en erreur" >&2; return 1; }
  echo "   $dir : $(grep -E '^(Plan: |No changes\.)' "$out" | head -1)"
  [[ $code -eq 2 ]] && terraform -chdir="$dir" apply -input=false -no-color "$plan" | tail -1
  return 0
}

inventory() {
  say "Ressources du projet encore présentes"
  for r in "$REGION" us-east-1; do
    aws resourcegroupstaggingapi get-resources --region "$r" --tag-filters Key=Project,Values=rag \
      --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n' | grep . | sed "s/^/   [$r] /" || true
  done
  aws s3api list-buckets --query "Buckets[?starts_with(Name, 'rag-')].Name" --output text | tr '\t' '\n' | grep . \
    | sed 's/^/   [s3] /' || true
  aws ecr describe-repositories --region "$REGION" --query "repositories[?starts_with(repositoryName, 'rag-')].repositoryName" \
    --output text 2>/dev/null | tr '\t' '\n' | grep . | sed 's/^/   [ecr] /' || true
  aws cloudfront list-distributions --query "DistributionList.Items[?contains(Comment, 'rag-')].[Id,Comment]" \
    --output text 2>/dev/null | grep . | sed 's/^/   [cloudfront] /' || true
  aws budgets describe-budgets --account-id "$ACCOUNT" --query "Budgets[?starts_with(BudgetName, 'rag-')].BudgetName" \
    --output text 2>/dev/null | tr '\t' '\n' | grep . | sed 's/^/   [budget] /' || true
  aws iam list-roles --query "Roles[?starts_with(RoleName, 'rag-') || starts_with(RoleName, 'github-rag-')].RoleName" \
    --output text | tr '\t' '\n' | grep . | sed 's/^/   [iam] /' || true
  for kind in agent-runtimes:agentRuntimes:agentRuntimeName gateways:items:name memories:memories:id policy-engines:policyEngines:name; do
    IFS=: read -r cmd key field <<<"$kind"
    aws bedrock-agentcore-control "list-$cmd" --region "$REGION" --query "$key[].$field" --output text 2>/dev/null \
      | tr '\t' '\n' | grep . | sed "s/^/   [agentcore $cmd] /" || true
  done
  aws wafv2 list-web-acls --region us-east-1 --scope CLOUDFRONT --query "WebACLs[?starts_with(Name, 'rag-')].Name" \
    --output text 2>/dev/null | tr '\t' '\n' | grep . | sed 's/^/   [waf] /' || true
  aws cloudtrail describe-trails --region "$REGION" --query "trailList[?starts_with(Name, 'rag-')].Name" \
    --output text 2>/dev/null | tr '\t' '\n' | grep . | sed 's/^/   [cloudtrail] /' || true
  aws iam list-open-id-connect-providers --query 'OpenIDConnectProviderList[].Arn' --output text \
    | tr '\t' '\n' | grep token.actions.githubusercontent.com | sed 's/^/   [oidc] /' || true
  for prefix in /aws/lambda/rag- /aws/bedrock-agentcore aws/spans; do
    aws logs describe-log-groups --region "$REGION" --log-group-name-prefix "$prefix" --query 'logGroups[].logGroupName' \
      --output text 2>/dev/null | tr '\t' '\n' | grep . | sed 's/^/   [journaux] /' || true
  done
  aws ssm describe-parameters --region "$REGION" --parameter-filters Key=Name,Option=BeginsWith,Values=/rag/ \
    --query 'Parameters[].Name' --output text | tr '\t' '\n' | grep . | sed 's/^/   [ssm, gratuit] /' || true
  say "Hors projet (compte)"
  for r in "$REGION" us-west-2 us-east-1; do
    for k in $(aws kms list-keys --region "$r" --query 'Keys[].KeyId' --output text); do
      aws kms describe-key --region "$r" --key-id "$k" \
        --query 'KeyMetadata.[KeyManager,KeyState,Description]' --output text | grep '^CUSTOMER' \
        | sed "s/^/   [kms $r, 1 \$\/mois sauf PendingDeletion] /" || true
    done
  done
}

down() {
  inventory
  say "⚠️  DESTRUCTION INTÉGRALE : démos dev et prod, vecteurs, images, OIDC de la CI, budget, état Terraform."
  echo "   Les workflows GitHub échoueront jusqu'à « scripts/everything.sh up »."
  read -r -p "   Tape « TOUT DÉTRUIRE » pour confirmer : " answer
  [[ "$answer" == "TOUT DÉTRUIRE" ]] || { echo "Abandon."; exit 1; }

  say "1. Sauvegarde des vecteurs (ils ne se recalculent qu'avec des appels à Bedrock)"
  local saved=""
  for env in dev prod; do
    [[ -n "$(param "/rag/$env/vector-store/bucket-name")" ]] || continue
    file="backups/vectors-$env-$(date -u +%Y%m%dT%H%M%SZ).json"
    if uv run python scripts/copy_vectors.py export "$env" "$file"; then saved="$file"; break; fi
  done
  [[ -n "$saved" ]] || { echo "❌ Aucune sauvegarde des vecteurs : destruction annulée." >&2; exit 1; }

  say "2. Couche account (budget, coupe-circuit, Transaction Search), tant que les contrats des environnements existent"
  bucket_exists "$STATE_BUCKET" && tf infra/account destroy
  # Retirer Transaction Search de Terraform ne le désactive pas (ADR-0085) : les traces retournent à X-Ray.
  aws xray update-trace-segment-destination --region "$REGION" --destination XRay >/dev/null && echo "   Transaction Search désactivé"

  say "3. Environnements (prod puis dev : observability → edge → bff → agent → gateway → tools)"
  scripts/env.sh down all --yes

  say "4. Données (index et bucket de vecteurs : prevent_destroy, donc par l'API puis retirés de l'état)"
  for env in prod dev; do
    bucket="$(param "/rag/$env/vector-store/bucket-name")"; index="$(param "/rag/$env/vector-store/index-name")"
    if [[ -n "$bucket" ]]; then
      aws s3vectors delete-index --region "$REGION" --vector-bucket-name "$bucket" --index-name "$index" 2>/dev/null || true
      aws s3vectors delete-vector-bucket --region "$REGION" --vector-bucket-name "$bucket" 2>/dev/null || true
      echo "   $env : $bucket/$index supprimés"
      terraform -chdir="infra/envs/$env/data" init -input=false -no-color >/dev/null
      terraform -chdir="infra/envs/$env/data" state rm module.layer.module.vector_store >/dev/null 2>&1 || true
    fi
    tf "infra/envs/$env/data" destroy
  done

  say "5. Couche shared (dépôt ECR de l'agent et images : prevent_destroy, donc par l'API ; puis OIDC, rôles, limite)"
  terraform -chdir=infra/shared init -input=false -no-color >/dev/null
  repo="$(param /rag/shared/agent-registry/repository-name)"
  if [[ -n "$repo" ]]; then
    aws ecr delete-repository --region "$REGION" --repository-name "$repo" --force >/dev/null && echo "   $repo supprimé"
    terraform -chdir=infra/shared state rm module.agent_registry >/dev/null 2>&1 || true
  fi
  tf infra/shared destroy

  say "6. Bucket d'état (en dernier : toutes les versions, puis le bucket)"
  if bucket_exists "$STATE_BUCKET"; then
    uv run python - "$STATE_BUCKET" <<'PY'
import sys, boto3
bucket = boto3.resource("s3").Bucket(sys.argv[1])
bucket.object_versions.delete()  # versions et marqueurs de suppression (bucket versionné)
bucket.delete()
print(f"   {sys.argv[1]} supprimé")
PY
  fi

  if $PURGE; then
    say "7. Paramètres SSM hors Terraform (--purge-parameters)"
    aws ssm delete-parameter --region "$REGION" --name /rag/shared/alert-email 2>/dev/null \
      && echo "   /rag/shared/alert-email supprimé" || true
  fi

  inventory
  say "✅ Projet détruit. Sauvegarde des vecteurs : $saved (à conserver pour « up »)"
  cat <<EOF
   S'il en reste (voir l'inventaire, section « Hors projet ») : les clés KMS d'IAM Identity Center (1 \$/mois
   chacune). Pour les retirer :
     1) aws sso-admin list-instances --query 'Instances[0].InstanceArn' --output text
     2) aws sso-admin update-instance --instance-arn <arn> --encryption-configuration KeyType=AWS_OWNED_KMS_KEY
     3) vérifier qu'une nouvelle connexion SSO fonctionne (aws sso login --profile rag-dev)
     4) aws kms schedule-key-deletion --key-id <clé> --pending-window-in-days 30 (région principale ET réplique)
        Une clé en attente de suppression n'est plus facturée ; l'annulation reste possible pendant 30 jours.
EOF
}

up() {
  local backup="${2:-}"
  [[ -f "$backup" ]] || { echo "Sauvegarde des vecteurs introuvable : scripts/everything.sh up backups/<fichier>.json" >&2; exit 1; }
  docker info >/dev/null 2>&1 || { echo "Docker est nécessaire (reconstruction des images) : lance Docker Desktop." >&2; exit 1; }
  say "Reconstruction depuis zéro (sauvegarde : $backup)"
  read -r -p "   Continuer ? [o/N] " answer
  [[ "$answer" =~ ^[oOyY]$ ]] || { echo "Abandon."; exit 1; }

  say "1. Bucket d'état (amorçage : état local, puis migré dans le bucket, ADR-0041)"
  if ! bucket_exists "$STATE_BUCKET"; then
    mv infra/bootstrap/backend.tf "$WORK/backend.tf"
    trap 'mv "$WORK/backend.tf" infra/bootstrap/backend.tf 2>/dev/null; rm -rf "$WORK"' EXIT
    rm -rf infra/bootstrap/.terraform infra/bootstrap/terraform.tfstate*
    tf infra/bootstrap plan
    mv "$WORK/backend.tf" infra/bootstrap/backend.tf
    terraform -chdir=infra/bootstrap init -input=false -no-color -migrate-state -force-copy >/dev/null
    rm -f infra/bootstrap/terraform.tfstate infra/bootstrap/terraform.tfstate.backup
    echo "   état du bootstrap migré dans $STATE_BUCKET"
  fi

  say "2. Couche shared (registre d'images, OIDC de la CI, limite de permissions)"
  tf infra/shared plan

  say "3. Images de l'agent désignées par les environnements (reconstruites depuis LEUR commit, ADR-0080)"
  url="$(param /rag/shared/agent-registry/repository-url)"
  aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${url%%/*}" >/dev/null
  for tfvars in infra/envs/*/agent/terraform.tfvars; do
    [[ -f "$tfvars" ]] && sed -nE 's/^image_tag *= *"([0-9a-f]{12})".*/\1/p' "$tfvars"
  done | sort -u | while read -r tag; do
    if aws ecr describe-images --region "$REGION" --repository-name "${url##*/}" --image-ids imageTag="$tag" >/dev/null 2>&1; then
      echo "   $tag déjà présente"; continue
    fi
    git worktree add -f "$WORK/$tag" "$tag" >/dev/null 2>&1
    docker buildx build --platform linux/arm64 --provenance=false --sbom=false -f "$WORK/$tag/Dockerfile.runtime" \
      -t "$url:$tag" --push "$WORK/$tag" >/dev/null
    git worktree remove --force "$WORK/$tag"
    echo "   $tag construite et envoyée"
  done

  say "4. Environnements (dev, vecteurs restaurés depuis la sauvegarde ; prod, vecteurs copiés depuis dev)"
  VECTORS_BACKUP="$backup" scripts/env.sh up dev --yes
  scripts/env.sh up prod --yes

  # La couche account (budget, coupe-circuit, Transaction Search) est réappliquée à la fin de chaque « env.sh up ».

  say "✅ Reconstruit. À faire :"
  echo "   - confirmer les e-mails « Subscription Confirmation » (alertes dev, prod, et budget du compte) ;"
  echo "   - les adresses CloudFront sont NOUVELLES (voir ci-dessus) ; les rôles de la CI gardent leurs noms ;"
  echo "   - si une souscription au forfait CloudFront échoue : console, puis terraform import (ADR-0068)."
}

case "$ACTION" in
  inventory) inventory ;;
  down) down ;;
  up) up "$@" ;;
esac
