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
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

Frontend (served by the backend in dev):  
Open http://localhost:8080

## Deploy (Phase 5)

```bash
# Build and push
gcloud builds submit --config cloudbuild.yaml .

# Deploy to Cloud Run
gcloud run deploy drivecare-relay \
  --image=us-central1-docker.pkg.dev/drivecare-v2/drivecare/relay:latest \
  --region=us-central1 \
  --service-account=drivecare-relay@drivecare-v2.iam.gserviceaccount.com \
  --min-instances=0 --max-instances=10 \
  --project=drivecare-v2
```

## Teardown

```bash
bash infra/teardown.sh
```

## Project Structure

```
drivecare-live/
├── infra/
│   ├── setup.sh          # idempotent GCP bootstrap
│   └── teardown.sh       # clean teardown
├── backend/
│   ├── Dockerfile
│   ├── main.py           # FastAPI app + WebSocket endpoint
│   ├── agent/
│   │   ├── runner.py     # ADK InMemoryRunner + LiveRequestQueue
│   │   ├── system_prompt.py
│   │   └── tools/        # 5 ADK tool stubs
│   ├── auth.py           # Firebase token verification
│   ├── firestore.py      # vehicle profile helpers
│   └── requirements.txt
├── frontend/
│   ├── index.html        # PWA shell
│   ├── app.js            # WebSocket client + mic/camera
│   └── manifest.json
├── tests/
│   ├── test_tools.py
│   ├── test_ws.py
│   └── eval/cases.json   # ≥15 eval cases
├── cloudbuild.yaml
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
