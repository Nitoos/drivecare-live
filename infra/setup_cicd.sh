#!/usr/bin/env bash
# DriveCare Live — CI/CD setup
# Creates a Cloud Build trigger that auto-deploys on push to main.
#
# PREREQUISITE: Connect your GitHub repo to Cloud Build once in the console:
#   https://console.cloud.google.com/cloud-build/triggers/connect?project=drivecare-v2
# Then run this script.

set -euo pipefail

PROJECT=drivecare-v2
REGION=us-central1
TRIGGER_NAME=drivecare-deploy-on-push

BOLD='\033[1m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
step() { echo -e "\n${BOLD}==> $*${NC}"; }
ok()   { echo -e "    ${GREEN}✓${NC} $*"; }
warn() { echo -e "    ${YELLOW}⚠${NC}  $*"; }

# ── 1. Check GitHub connection ─────────────────────────────────────────────────
step "Checking Cloud Build GitHub connections"
CONNECTIONS=$(gcloud builds connections list \
  --region="$REGION" --project="$PROJECT" \
  --format="value(name)" 2>/dev/null || echo "")

if [ -z "$CONNECTIONS" ]; then
  warn "No GitHub connection found. Connect your repo first:"
  echo ""
  echo "  1. Open: https://console.cloud.google.com/cloud-build/triggers/connect?project=$PROJECT"
  echo "  2. Choose GitHub and authenticate."
  echo "  3. Install the Cloud Build GitHub App on your repo."
  echo "  4. Re-run this script."
  exit 1
fi
ok "GitHub connection exists"

# ── 2. Create trigger (idempotent) ─────────────────────────────────────────────
step "Creating Cloud Build trigger: $TRIGGER_NAME"

EXISTING=$(gcloud builds triggers list \
  --project="$PROJECT" \
  --filter="name=$TRIGGER_NAME" \
  --format="value(name)" 2>/dev/null || echo "")

if [ -n "$EXISTING" ]; then
  ok "Trigger already exists: $TRIGGER_NAME"
else
  # Prompt for repo details
  read -rp "  GitHub owner (e.g. your-username): " GH_OWNER
  read -rp "  GitHub repo name (e.g. drivecare-live): " GH_REPO

  gcloud builds triggers create github \
    --name="$TRIGGER_NAME" \
    --repo-owner="$GH_OWNER" \
    --repo-name="$GH_REPO" \
    --branch-pattern='^main$' \
    --build-config=cloudbuild.yaml \
    --project="$PROJECT" \
    --region="$REGION"
  ok "Trigger created: push to main → build + deploy"
fi

echo ""
echo -e "${BOLD}==> CI/CD setup complete!${NC}"
echo "    Trigger:    $TRIGGER_NAME"
echo "    Branch:     main"
echo "    Pipeline:   cloudbuild.yaml (build → push → deploy)"
echo ""
echo "    View triggers: https://console.cloud.google.com/cloud-build/triggers?project=$PROJECT"
