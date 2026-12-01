#!/usr/bin/env bash
# DriveCare Live — Teardown script
# WARNING: Deletes all DriveCare Live GCP resources. Irreversible.
# Firestore database is NOT deleted (requires manual console action).

set -euo pipefail

PROJECT=drivecare-v2
REGION=us-central1
SA_NAME=drivecare-relay
SA_EMAIL="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
BUCKET="${PROJECT}-media"
REGISTRY=drivecare

BOLD='\033[1m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; NC='\033[0m'

echo -e "${RED}${BOLD}WARNING: This will permanently delete DriveCare Live resources in $PROJECT.${NC}"
echo ""
echo "Resources that will be deleted:"
echo "  - Cloud Run service (drivecare-relay) — if deployed"
echo "  - Artifact Registry repository ($REGISTRY)"
echo "  - Cloud Storage bucket (gs://$BUCKET) and all its contents"
echo "  - Secret Manager secrets (gemini-api-key, firebase-admin-sdk)"
echo "  - IAM service account ($SA_EMAIL)"
echo ""
echo -e "${YELLOW}Resources that will NOT be deleted (require manual action):${NC}"
echo "  - Firestore database (go to console to delete)"
echo "  - Firebase project setup"
echo "  - Budget alerts"
echo ""
read -rp "Type 'delete drivecare-v2' to confirm: " CONFIRM
if [ "$CONFIRM" != "delete drivecare-v2" ]; then
  echo "Aborted."
  exit 1
fi

step() { echo -e "\n${BOLD}==> $*${NC}"; }
ok()   { echo "    ✓ $*"; }
skip() { echo "    (skipping — not found)"; }

step "Deleting Cloud Run service"
gcloud run services delete drivecare-relay \
  --region="$REGION" --project="$PROJECT" --quiet 2>/dev/null && ok "Deleted" || skip

step "Deleting Artifact Registry repository: $REGISTRY"
gcloud artifacts repositories delete "$REGISTRY" \
  --location="$REGION" --project="$PROJECT" --quiet 2>/dev/null && ok "Deleted" || skip

step "Deleting Cloud Storage bucket: gs://$BUCKET"
gcloud storage rm -r "gs://$BUCKET" 2>/dev/null && ok "Deleted" || skip

step "Deleting Secret Manager secrets"
for SECRET in gemini-api-key firebase-admin-sdk; do
  gcloud secrets delete "$SECRET" \
    --project="$PROJECT" --quiet 2>/dev/null && ok "Deleted: $SECRET" || echo "    (skipping $SECRET — not found)"
done

step "Deleting service account: $SA_EMAIL"
gcloud iam service-accounts delete "$SA_EMAIL" \
  --project="$PROJECT" --quiet 2>/dev/null && ok "Deleted" || skip

echo ""
echo -e "${BOLD}==> Teardown complete.${NC}"
echo ""
echo "To delete Firestore: https://console.cloud.google.com/firestore?project=$PROJECT"
echo "To delete Budget alert: https://console.cloud.google.com/billing/budgets"
