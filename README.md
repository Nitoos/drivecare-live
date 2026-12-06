# DriveCare Live

Real-time voice + vision AI assistant for vehicle owners, built on Gemini Live API (Google Cloud).  
Speaks Hinglish and Tanglish. Books, dispatches, and files claims through natural conversation.

## Architecture

```
Mobile PWA (mic + camera)
  → WSS /ws/session
    → Cloud Run drivecare-relay (FastAPI + ADK)
      → Vertex AI gemini-3.8-live (BidiGenerateContent)
      → ADK Tools: dispatch_roadside | find_charger | manual_lookup | book_service | file_claim
      → Firestore (vehicle profiles, service history, claims)
      → Cloud Storage (damage photos, claim attachments)
      → Secret Manager (API keys)
```

## Prerequisites

- GCP project `drivecare-v2` with billing enabled
- `gcloud` CLI authenticated: `gcloud auth login`
- `gcloud` application-default credentials: `gcloud auth application-default login`
- Docker (for local dev + build)
- Python 3.11+

## Setup (Phase 2 — Bootstrap Infra)

```bash
bash infra/setup.sh
```

This script is idempotent — safe to re-run.  
After it completes, replace the placeholder secrets:

```bash
# 1. Gemini API key (Vertex AI service account JSON or API key)
gcloud secrets versions add gemini-api-key \
  --data-file=<path-to-gemini-key> \
  --project=drivecare-v2

# 2. Firebase Admin SDK service account JSON
gcloud secrets versions add firebase-admin-sdk \
  --data-file=<path-to-firebase-admin.json> \
  --project=drivecare-v2
```

Then enable Firebase Authentication (phone OTP) at:  
https://console.firebase.google.com/project/drivecare-v2/authentication

## Local Development (Phase 3)

```bash
# 1. Set up ADC (used for Vertex AI + Firestore + Secret Manager)
gcloud auth application-default login

# 2. Install dependencies
cd backend
pip install -r requirements.txt

# 3. Copy env file and enable demo mode
cp .env.example .env        # DEMO_MODE=true is already set

# 4. (Optional) Seed demo vehicle in Firestore
python seed_demo.py

# 5. Start the server
uvicorn fast_api_app:app --reload --port 8080
```

Frontend is served by the backend.  
Open http://localhost:8080 — tap **Demo Mode** to skip phone OTP.

## Deploy (Phase 5)

**Option A — Cloud Build (CI/CD, recommended):**
```bash
# Build, push, and deploy in one step
gcloud builds submit --config cloudbuild.yaml . --project=drivecare-v2
```

**Option B — Local Docker + manual deploy:**
```bash
bash infra/deploy.sh
```

**Cloud Run config applied by both paths:**
- Region: `us-central1` (required for Gemini Live API)
- Timeout: 3600 s (WebSocket sessions up to 15 min)
- Max instances: 1 (InMemorySessionService is not shared across instances)
- Secrets: `firebase-admin-sdk` mounted as `FIREBASE_ADMIN_SDK_JSON`
- `DEMO_MODE` is **not set** — judges use Firebase phone OTP in production

**To enable Demo Mode for a specific judge session** (temporary, remove after demo):
```bash
gcloud run services update drivecare-relay \
  --update-env-vars=DEMO_MODE=true \
  --region=us-central1 --project=drivecare-v2
# After demo:
gcloud run services update drivecare-relay \
  --remove-env-vars=DEMO_MODE \
  --region=us-central1 --project=drivecare-v2
```

## Teardown

```bash
bash infra/teardown.sh
```

## Project Structure

```
drivecare-live/
├── infra/
│   ├── setup.sh              # idempotent GCP bootstrap
│   └── teardown.sh           # clean teardown
├── backend/
│   ├── Dockerfile            # multi-stage; build context is project root
│   ├── requirements.txt
│   ├── .env.example          # copy to .env before running locally
│   ├── fast_api_app.py       # FastAPI app — auth-gated /ws WebSocket + session endpoint
│   ├── auth.py               # Firebase token verify + demo bypass
│   ├── firestore_client.py   # vehicle CRUD helpers
│   ├── seed_demo.py          # seeds demo-nexon vehicle in Firestore
│   └── agent/
│       ├── agent.py          # ADK root_agent (gemini-3.8-live, Aoede voice, 5 tools)
│       ├── system_prompt.py  # Hinglish + Tanglish bilingual voice instruction
│       └── tools/
│           ├── dispatch_roadside.py
│           ├── find_charger.py
│           ├── manual_lookup.py
│           ├── book_service.py
│           └── file_claim.py     # all mocked stubs
├── frontend/
│   ├── index.html            # PWA shell — login + assistant UI
│   ├── app.js                # WebSocket client, mic 16kHz PCM, 24kHz playback, photo stub
│   └── manifest.json
├── tests/
│   └── eval/                 # Phase 4: ≥15 eval cases
├── README.md
└── DECISIONS.md
```

## Demo

Hackathon judges: use the **Demo Mode** button on the login screen to skip Firebase phone OTP.

Demo flow to show:
1. Open the app → tap Demo Mode
2. Tap the mic → say "Meri gaadi mein engine light aa rahi hai"  
   → Gemini explains the warning light from the vehicle manual
3. Say "Service book karo agle hafte"  
   → Gemini proposes a workshop slot and asks for confirmation
4. Say "Haan, confirm karo"  
   → `book_service` tool fires, appointment confirmed
5. Tap camera icon → upload a photo → say "Accident ho gaya, claim file karo"  
   → `file_claim` tool fires, claim ID returned
