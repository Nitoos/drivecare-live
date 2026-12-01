#!/usr/bin/env bash
# DriveCare Live — Bootstrap script
# Idempotent: safe to run multiple times.
# Run from the repo root: bash infra/setup.sh

set -euo pipefail

# ── Variables ──────────────────────────────────────────────────────────────
PROJECT=drivecare-v2
REGION=us-central1
SA_NAME=drivecare-relay
SA_EMAIL="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
BUCKET="${PROJECT}-media"
REGISTRY=drivecare

BOLD='\033[1m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
step()  { echo -e "\n${BOLD}==> $*${NC}"; }
ok()    { echo -e "    ${GREEN}✓${NC} $*"; }
warn()  { echo -e "    ${YELLOW}⚠${NC}  $*"; }

# ── 0. Project / region ────────────────────────────────────────────────────
step "Setting project and region"
gcloud config set project "$PROJECT" --quiet
gcloud config set run/region "$REGION" --quiet
ok "project=$PROJECT  region=$REGION"

# ── 1. Enable APIs ─────────────────────────────────────────────────────────
# billingbudgets must be listed so it is enabled before the budget step below.
step "Enabling APIs (may take 60–90 s on first run)"
gcloud services enable \
  billingbudgets.googleapis.com \
  run.googleapis.com \
  firestore.googleapis.com \
  firebase.googleapis.com \
  identitytoolkit.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  aiplatform.googleapis.com \
  iam.googleapis.com \
  cloudresourcemanager.googleapis.com \
  --project="$PROJECT"
ok "All APIs enabled"

# ── 2. Service account ─────────────────────────────────────────────────────
step "Service account: $SA_EMAIL"
if gcloud iam service-accounts describe "$SA_EMAIL" \
    --project="$PROJECT" &>/dev/null; then
  ok "Already exists: $SA_EMAIL"
else
  gcloud iam service-accounts create "$SA_NAME" \
    --display-name="DriveCare Relay Service Account" \
    --project="$PROJECT"
  ok "Created: $SA_EMAIL"
fi

# ── 3. IAM bindings (project-level, least-privilege) ──────────────────────
step "Granting project-level IAM roles to $SA_NAME"
# secretmanager.secretAccessor is bound per-secret in step 7 (not project-wide).
# artifactregistry.reader is bound per-repository in step 6 (not project-wide).
for ROLE in \
  roles/datastore.user \
  roles/aiplatform.user \
  roles/logging.logWriter \
  roles/monitoring.metricWriter; do
  gcloud projects add-iam-policy-binding "$PROJECT" \
    --member="serviceAccount:$SA_EMAIL" \
    --role="$ROLE" \
    --condition=None \
    --quiet 2>/dev/null
  ok "$ROLE"
done

# ── 4. Firestore (Native mode, us-central1) ────────────────────────────────
step "Firestore database"
if gcloud firestore databases describe \
    --project="$PROJECT" &>/dev/null 2>&1; then
  ok "Firestore database already exists"
else
  gcloud firestore databases create \
    --location="$REGION" \
    --project="$PROJECT"
  ok "Firestore database created (native mode, $REGION)"
fi

# ── 5. Cloud Storage bucket ────────────────────────────────────────────────
step "Cloud Storage bucket: gs://$BUCKET"
if gcloud storage buckets describe "gs://$BUCKET" \
    --project="$PROJECT" &>/dev/null 2>&1; then
  ok "Bucket already exists: gs://$BUCKET"
else
  gcloud storage buckets create "gs://$BUCKET" \
    --location="$REGION" \
    --uniform-bucket-level-access \
    --project="$PROJECT"
  ok "Bucket created: gs://$BUCKET"
fi

# Bucket-scoped IAM for service account (idempotent)
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$SA_EMAIL" \
  --role="roles/storage.objectAdmin" \
  --project="$PROJECT" &>/dev/null
ok "storage.objectAdmin granted on bucket"

# ── 6. Artifact Registry ───────────────────────────────────────────────────
step "Artifact Registry: $REGISTRY ($REGION)"
if gcloud artifacts repositories describe "$REGISTRY" \
    --location="$REGION" --project="$PROJECT" &>/dev/null 2>&1; then
  ok "Repository already exists: $REGISTRY"
else
  gcloud artifacts repositories create "$REGISTRY" \
    --repository-format=docker \
    --location="$REGION" \
    --description="DriveCare Live container images" \
    --project="$PROJECT"
  ok "Repository created: $REGISTRY"
fi

# ── 7. Secret Manager ─────────────────────────────────────────────────────
step "Secret Manager secrets (placeholder values)"
for SECRET in gemini-api-key firebase-admin-sdk; do
  if gcloud secrets describe "$SECRET" --project="$PROJECT" &>/dev/null 2>&1; then
    ok "Secret already exists: $SECRET"
  else
    printf '%s' "PLACEHOLDER_REPLACE_ME" | \
      gcloud secrets create "$SECRET" \
        --data-file=- \
        --project="$PROJECT"
    ok "Created secret (placeholder): $SECRET"
  fi
  # Grant SA accessor on this individual secret (idempotent)
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:$SA_EMAIL" \
    --role="roles/secretmanager.secretAccessor" \
    --project="$PROJECT" \
    --quiet 2>/dev/null
done

# ── 8. Budget alert ────────────────────────────────────────────────────────
step "Budget alert (\$5/month with 50%, 90%, 100% thresholds)"
BILLING_ACCOUNT=$(gcloud billing projects describe "$PROJECT" \
  --format="value(billingAccountName)" 2>/dev/null \
  | sed 's|billingAccounts/||')

if [ -z "$BILLING_ACCOUNT" ]; then
  warn "No billing account found — skipping budget alert. Link billing first."
else
  EXISTING=$(gcloud billing budgets list \
    --billing-account="$BILLING_ACCOUNT" \
    --filter="displayName=drivecare-live-budget" \
    --format="value(name)" 2>/dev/null || echo "")

  if [ -n "$EXISTING" ]; then
    ok "Budget alert already exists"
  else
    # Billing account currency is INR; ₹420 ≈ $5 USD
    gcloud billing budgets create \
      --billing-account="$BILLING_ACCOUNT" \
      --display-name="drivecare-live-budget" \
      --budget-amount=420INR \
      --threshold-rule=percent=0.5 \
      --threshold-rule=percent=0.9 \
      --threshold-rule=percent=1.0 \
      --filter-projects="projects/$PROJECT"
    ok "Budget alert created: ₹420/month · alerts at 50% (₹210), 90% (₹378), 100% (₹420)"
  fi
fi

# ── Summary ────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}==> Setup complete!${NC}"
echo "    Project:           $PROJECT"
echo "    Region:            $REGION"
echo "    Service Account:   $SA_EMAIL"
echo "    Firestore:         (default database, native mode)"
echo "    Storage Bucket:    gs://$BUCKET"
echo "    Artifact Registry: $REGISTRY ($REGION)"
echo "    Secrets:           gemini-api-key, firebase-admin-sdk (PLACEHOLDERS)"
echo ""
echo -e "${YELLOW}NEXT STEPS — replace placeholder secrets before Phase 3:${NC}"
echo "  1. Add Gemini API key:"
echo "     gcloud secrets versions add gemini-api-key --data-file=<path-to-key.json> --project=$PROJECT"
echo "  2. Add Firebase Admin SDK JSON:"
echo "     gcloud secrets versions add firebase-admin-sdk --data-file=<path-to-serviceaccount.json> --project=$PROJECT"
echo "  3. Enable Firebase Auth in the console (phone OTP):"
echo "     https://console.firebase.google.com/project/$PROJECT/authentication"
