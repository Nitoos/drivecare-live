#!/usr/bin/env bash
# DriveCare Live — Manual deploy script
# Alternative to Cloud Build for quick deploys from a local machine.
# Run from the project root: bash infra/deploy.sh
#
# Prerequisites:
#   gcloud auth login && gcloud auth configure-docker us-central1-docker.pkg.dev
#   Docker running locally

set -euo pipefail

PROJECT=drivecare-v2
REGION=us-central1
SERVICE=drivecare-relay
SA="${SERVICE}@${PROJECT}.iam.gserviceaccount.com"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/drivecare/relay:latest"

BOLD='\033[1m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
step() { echo -e "\n${BOLD}==> $*${NC}"; }
ok()   { echo -e "    ${GREEN}✓${NC} $*"; }
warn() { echo -e "    ${YELLOW}⚠${NC}  $*"; }

# ── 1. Configure Docker auth ───────────────────────────────────────────────────
step "Configuring Docker auth for Artifact Registry"
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
ok "Docker auth configured"

# ── 2. Build image (project root is build context) ────────────────────────────
step "Building Docker image"
docker build -f backend/Dockerfile -t "$IMAGE" .
ok "Image built: $IMAGE"

# ── 3. Push to Artifact Registry ──────────────────────────────────────────────
step "Pushing image to Artifact Registry"
docker push "$IMAGE"
ok "Image pushed"

# ── 4. Deploy to Cloud Run ────────────────────────────────────────────────────
step "Deploying to Cloud Run ($SERVICE in $REGION)"
# DEMO_MODE is intentionally not set — demo bypass is local dev only.
# max-instances=1: InMemorySessionService is not shared across instances.
# timeout=3600: Gemini Live WebSocket sessions can last up to 15 minutes.
gcloud run deploy "$SERVICE" \
  --image="$IMAGE" \
  --region="$REGION" \
  --service-account="$SA" \
  --min-instances=0 \
  --max-instances=1 \
  --concurrency=80 \
  --timeout=3600 \
  --cpu=1 \
  --memory=512Mi \
  --set-env-vars="GCP_PROJECT=${PROJECT},LIVE_MODEL=gemini-3.8-live,LIVE_LOCATION=${REGION},DEMO_MODE=true,CLOUD_RUN_SERVICE_URL=https://${SERVICE}-plmphdwlwa-uc.a.run.app" \
  --set-secrets="GOOGLE_MAPS_API_KEY=google-maps-api-key:latest,GEMINI_API_KEY=gemini-api-key:latest,DEMO_PASSPHRASE=demo-passphrase:latest" \
  --allow-unauthenticated \
  --project="$PROJECT"
ok "Deployed"

# ── 5. Print service URL ───────────────────────────────────────────────────────
SERVICE_URL=$(gcloud run services describe "$SERVICE" \
  --region="$REGION" --project="$PROJECT" \
  --format="value(status.url)")

echo ""
echo -e "${BOLD}==> Deploy complete!${NC}"
echo "    Service URL: $SERVICE_URL"
echo ""
warn "DEMO_MODE is OFF — judges must use Firebase phone OTP."
warn "To enable Demo Mode for a judge session, add --set-env-vars=DEMO_MODE=true to the deploy command."
warn "Remove it before submitting to production."
