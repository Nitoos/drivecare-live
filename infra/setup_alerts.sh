#!/usr/bin/env bash
# DriveCare Live — Monitoring alerts setup
# Creates:
#   1. An email notification channel
#   2. Alert: High 5xx error rate (> 0.08 req/s over 5 min)
#   3. Alert: High p99 latency   (> 8000 ms over 5 min)
#
# Idempotent: skips policies that already exist by displayName.
# Run from anywhere: bash infra/setup_alerts.sh

set -euo pipefail

PROJECT=drivecare-v2

BOLD='\033[1m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
step() { echo -e "\n${BOLD}==> $*${NC}"; }
ok()   { echo -e "    ${GREEN}✓${NC} $*"; }
warn() { echo -e "    ${YELLOW}⚠${NC}  $*"; }

# ── 1. Email notification channel ─────────────────────────────────────────────
step "Creating email notification channel"
read -rp "  Enter alert notification email: " ALERT_EMAIL

CHANNEL_NAME=$(gcloud alpha monitoring channels create \
  --channel-labels="email_address=${ALERT_EMAIL}" \
  --type=email \
  --display-name="DriveCare Alerts <${ALERT_EMAIL}>" \
  --project="$PROJECT" \
  --format="value(name)")
ok "Notification channel created: $CHANNEL_NAME"

# ── 2. 5xx error rate alert ────────────────────────────────────────────────────
step "Creating 5xx error rate alert policy"

POLICY_NAME_5XX="DriveCare — High 5xx Error Rate"
EXISTING_5XX=$(gcloud alpha monitoring policies list \
  --project="$PROJECT" \
  --filter="displayName=\"${POLICY_NAME_5XX}\"" \
  --format="value(name)" 2>/dev/null || echo "")

if [ -n "$EXISTING_5XX" ]; then
  ok "Policy already exists: ${POLICY_NAME_5XX}"
else
  TMPFILE_5XX=$(mktemp /tmp/drivecare-5xx-policy.XXXXXX.json)
  cat > "$TMPFILE_5XX" <<EOF
{
  "displayName": "DriveCare — High 5xx Error Rate",
  "notificationChannels": ["${CHANNEL_NAME}"],
  "conditions": [{
    "displayName": "Cloud Run 5xx errors > 5/min",
    "conditionThreshold": {
      "filter": "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"drivecare-relay\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\"",
      "aggregations": [{
        "alignmentPeriod": "60s",
        "perSeriesAligner": "ALIGN_RATE",
        "crossSeriesReducer": "REDUCE_SUM",
        "groupByFields": ["resource.labels.service_name"]
      }],
      "comparison": "COMPARISON_GT",
      "thresholdValue": 0.08,
      "duration": "300s",
      "trigger": {"count": 1}
    }
  }],
  "alertStrategy": {"autoClose": "1800s"},
  "combiner": "OR",
  "enabled": true
}
EOF
  gcloud alpha monitoring policies create \
    --policy-from-file="$TMPFILE_5XX" \
    --project="$PROJECT"
  rm -f "$TMPFILE_5XX"
  ok "Policy created: ${POLICY_NAME_5XX}"
fi

# ── 3. p99 latency alert ───────────────────────────────────────────────────────
step "Creating p99 latency alert policy"

POLICY_NAME_LAT="DriveCare — High Request Latency (p99 > 8s)"
EXISTING_LAT=$(gcloud alpha monitoring policies list \
  --project="$PROJECT" \
  --filter="displayName=\"${POLICY_NAME_LAT}\"" \
  --format="value(name)" 2>/dev/null || echo "")

if [ -n "$EXISTING_LAT" ]; then
  ok "Policy already exists: ${POLICY_NAME_LAT}"
else
  TMPFILE_LAT=$(mktemp /tmp/drivecare-latency-policy.XXXXXX.json)
  cat > "$TMPFILE_LAT" <<EOF
{
  "displayName": "DriveCare — High Request Latency (p99 > 8s)",
  "notificationChannels": ["${CHANNEL_NAME}"],
  "conditions": [{
    "displayName": "Cloud Run p99 latency > 8000ms",
    "conditionThreshold": {
      "filter": "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"drivecare-relay\" AND metric.type = \"run.googleapis.com/request_latencies\"",
      "aggregations": [{
        "alignmentPeriod": "60s",
        "perSeriesAligner": "ALIGN_PERCENTILE_99",
        "crossSeriesReducer": "REDUCE_MAX",
        "groupByFields": ["resource.labels.service_name"]
      }],
      "comparison": "COMPARISON_GT",
      "thresholdValue": 8000,
      "duration": "300s",
      "trigger": {"count": 1}
    }
  }],
  "alertStrategy": {"autoClose": "1800s"},
  "combiner": "OR",
  "enabled": true
}
EOF
  gcloud alpha monitoring policies create \
    --policy-from-file="$TMPFILE_LAT" \
    --project="$PROJECT"
  rm -f "$TMPFILE_LAT"
  ok "Policy created: ${POLICY_NAME_LAT}"
fi

# ── Summary ────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}==> Alerts setup complete!${NC}"
echo "    Notification email: ${ALERT_EMAIL}"
echo "    Policies created:   2"
echo ""
echo "    View alerts: https://console.cloud.google.com/monitoring/alerting?project=${PROJECT}"
