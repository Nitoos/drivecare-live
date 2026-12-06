# DriveCare Live — Operations Runbook

**Service:** `drivecare-relay` · **Region:** `us-central1` · **Project:** `drivecare-v2`

## Quick links

- Cloud Run: https://console.cloud.google.com/run/detail/us-central1/drivecare-relay/metrics?project=drivecare-v2
- Cloud Build: https://console.cloud.google.com/cloud-build/builds?project=drivecare-v2
- Logs: https://console.cloud.google.com/logs/query?project=drivecare-v2
- Alerts: https://console.cloud.google.com/monitoring/alerting?project=drivecare-v2
- Budget: https://console.cloud.google.com/billing/budgets?project=drivecare-v2

---

## 1. Health check

```bash
SERVICE_URL=$(gcloud run services describe drivecare-relay \
  --region=us-central1 --project=drivecare-v2 --format="value(status.url)")
curl -s "$SERVICE_URL/health"
# Expected: {"status":"ok","app":"drivecare"}
```

---

## 2. View logs

```bash
# Live tail — all log levels
gcloud logging tail \
  'resource.type="cloud_run_revision" resource.labels.service_name="drivecare-relay"' \
  --project=drivecare-v2

# Filter errors only
gcloud logging read \
  'resource.type="cloud_run_revision" resource.labels.service_name="drivecare-relay" severity>=ERROR' \
  --limit=50 --project=drivecare-v2 --format=json
```

---

## 3. Deploy

**CI/CD (normal path):** Push to `main` → Cloud Build auto-deploys.

**Manual redeploy (emergency):**

```bash
gcloud builds submit --config cloudbuild.yaml . --project=drivecare-v2
```

---

## 4. Roll back

```bash
# List recent revisions
gcloud run revisions list \
  --service=drivecare-relay --region=us-central1 --project=drivecare-v2

# Roll back to a specific revision
gcloud run services update-traffic drivecare-relay \
  --to-revisions=drivecare-relay-XXXXXXX=100 \
  --region=us-central1 --project=drivecare-v2
```

---

## 5. Incident playbook

### 5.1 WebSocket closes with 4001 (Authentication failed)

**Symptom:** Client gets `ev.code === 4001` immediately after connecting.

**Checks:**

1. Verify `firebase-admin-sdk` secret contains a valid service account JSON (not the placeholder):

   ```bash
   gcloud secrets versions access latest --secret=firebase-admin-sdk --project=drivecare-v2 \
     | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('type'), d.get('project_id'))"
   # Expected: service_account drivecare-v2
   ```

2. If `DEMO_MODE=true` is needed temporarily:

   ```bash
   gcloud run services update drivecare-relay \
     --update-env-vars=DEMO_MODE=true --region=us-central1 --project=drivecare-v2
   ```

3. Remove `DEMO_MODE` after demo:

   ```bash
   gcloud run services update drivecare-relay \
     --remove-env-vars=DEMO_MODE --region=us-central1 --project=drivecare-v2
   ```

### 5.2 WebSocket closes with 4004 (Session not found)

**Symptom:** Client receives 4004 close code on WebSocket upgrade.

**Cause:** `POST /sessions` and `WS /ws` landed on different Cloud Run instances. The service uses `InMemorySessionService`; sessions don't cross instances.

**Fix:** Confirm `--max-instances=1` is set:

```bash
gcloud run services describe drivecare-relay \
  --region=us-central1 --project=drivecare-v2 \
  --format="value(spec.template.metadata.annotations)"
# Look for: autoscaling.knative.dev/maxScale: "1"
```

If it was changed, redeploy:

```bash
gcloud run deploy drivecare-relay \
  --image=us-central1-docker.pkg.dev/drivecare-v2/drivecare/relay:latest \
  --max-instances=1 --region=us-central1 --project=drivecare-v2
```

### 5.3 Gemini Live API error (500 / model unavailable)

**Symptom:** ADK emits an event with `errorMessage` containing `UNAVAILABLE` or `RESOURCE_EXHAUSTED`.

**Checks:**

1. Verify Vertex AI quota in the console:
   https://console.cloud.google.com/iam-admin/quotas?project=drivecare-v2

2. Confirm region is `us-central1` (the only GA region for `gemini-3.8-live`):

   ```bash
   gcloud run services describe drivecare-relay \
     --region=us-central1 --project=drivecare-v2 \
     --format="value(spec.template.spec.containers[0].env)"
   # Look for: LIVE_LOCATION=us-central1
   ```

3. Check Vertex AI service health: https://status.cloud.google.com

### 5.4 High 5xx rate alert fires

**Alert:** "DriveCare — High 5xx Error Rate"

**Steps:**

1. Check error logs (section 2).
2. If the error is in the ADK runner (Gemini API error), see 5.3.
3. If the error is in Firebase auth, see 5.1.
4. If the error is in Firestore, check Firestore quotas:
   https://console.cloud.google.com/firestore?project=drivecare-v2
5. Roll back if a recent deploy caused the spike (section 4).

### 5.5 Budget alert fires (₹210 / 50%)

**Alert email:** "Budget alert: drivecare-live-budget reached 50%"

**Checks:**

1. View cost breakdown:
   https://console.cloud.google.com/billing/reports?project=drivecare-v2

2. The main cost drivers are:
   - Vertex AI `gemini-3.8-live` calls (charged per audio second)
   - Cloud Run CPU/memory (scales to zero when idle)

3. If Vertex AI spend is unexpected, check for runaway sessions:

   ```bash
   gcloud logging read \
     'resource.type="cloud_run_revision" textPayload=~"run_live started"' \
     --limit=100 --project=drivecare-v2
   ```

4. Scale to zero immediately if needed:

   ```bash
   gcloud run services update drivecare-relay \
     --min-instances=0 --max-instances=0 --region=us-central1 --project=drivecare-v2
   ```

   **Note:** `--max-instances=0` stops the service entirely. Restore with `--max-instances=1`.

---

## 6. Known limitations (prototype)

| Limitation | Impact | Mitigation |
|---|---|---|
| `InMemorySessionService` | Session lost on instance restart; 4004 if `max-instances > 1` | `--max-instances=1`; upgrade to Firestore-backed session service in v2 |
| `--max-instances=1` | Only one concurrent WebSocket session | Acceptable for demo; use Firestore sessions + increase max-instances in production |
| All 5 tools are mocked | No real OEM/insurer integration | Stubs return realistic data; production integration is a commercial step |
| Camera is a file-picker stub | No live damage video | JPEG frame streaming via `queue.send_realtime` deferred to v2 |
| Firebase Admin SDK placeholder | Phone OTP will fail until real SDK JSON is added | `gcloud secrets versions add firebase-admin-sdk --data-file=<path>` before demo |
