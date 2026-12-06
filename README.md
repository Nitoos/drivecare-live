# DriveCare Live

Real-time voice + vision AI assistant for Indian vehicle owners, built on the Gemini Live API (Google Cloud).  
Speaks English, Hinglish, and Tanglish — mirrors whatever language you use. Books services, dispatches roadside help, finds mechanics, and files insurance claims through natural conversation.

---

## Architecture

```
Browser PWA  (mic + camera)
  │
  ▼  WSS /ws?session_id=…&user_id=…
FastAPI + Google ADK  (Cloud Run)
  │
  ├─▶ Vertex AI  gemini-3.8-live  (BidiGenerateContent streaming)
  ├─▶ Firestore  (vehicle profiles, service history, claims)
  ├─▶ Cloud Vision  (damage photo analysis)
  └─▶ Google Maps Places API  (mechanic / EV charger search)
```

---

## Prerequisites

| Tool | Version | Why |
|---|---|---|
| Python | 3.11+ | Backend runtime |
| gcloud CLI | latest | ADC auth + deployment |
| GCP project | `drivecare-v2` | Vertex AI, Firestore, Cloud Run |
| Firebase project | same project | Phone OTP / ID token auth |

---

## Local Development

### 1. Authenticate with Google Cloud

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project drivecare-v2
```

### 2. Create and activate a virtual environment

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in any values you need. The defaults already set `DEMO_MODE=true` for local development — this lets you skip Firebase phone OTP.

Key variables:

| Variable | Required | Description |
|---|---|---|
| `GCP_PROJECT` | Yes | GCP project ID (`drivecare-v2`) |
| `DEMO_MODE` | Dev only | Set `true` to skip phone OTP auth |
| `DEMO_PASSPHRASE` | Dev only | Passphrase required when `DEMO_MODE=true`; set a strong value |
| `GOOGLE_MAPS_API_KEY` | Optional | Enables real mechanic/charger search; falls back to stub data if unset |
| `GEMINI_API_KEY` | Optional | AI Studio key for vision analysis; falls back to Vertex AI if unset |
| `FIREBASE_ADMIN_SDK_JSON` | Optional | Service account JSON string; uses ADC if unset |

### 4. (Optional) Seed a demo vehicle in Firestore

```bash
python seed_demo.py
```

This creates a demo Tata Nexon EV profile in Firestore linked to the demo user ID (`demo-judge-001`). Skip if Firestore is unreachable — the app still works without registered vehicles.

### 5. Start the server

```bash
.venv/bin/uvicorn fast_api_app:app --reload --port 8080
```

The frontend is served by the backend. Open **http://localhost:8080**.

---

## Running a Demo Session

1. Open the app in Chrome
2. Click **Get Started (Demo)** on the login screen
3. Enter the demo passphrase when prompted (shared separately — not stored in this repo)
4. Allow microphone access when prompted
5. Click the mic button (or press **Space**) and start talking

**Example voice flows to test:**

| What you say | What happens |
|---|---|
| "Engine light aa rahi hai" | Looks up the warning in the vehicle manual |
| "Nearby mechanic dhundho" | Searches Google Maps for repair shops |
| "Service book karo" | Proposes a workshop slot, asks for confirmation |
| "Roadside help chahiye" | Dispatches assistance, returns a ticket ID |
| *(upload a photo)* "Damage dekho" | Analyses the image with Gemini Vision |
| "Find me an EV charger" | Searches for nearby charging stations |

**Keyboard shortcuts:** `Space` = toggle mic · `Esc` = end session

---

## Project Structure

```
drivecare-live/
├── backend/
│   ├── fast_api_app.py          # FastAPI app — auth-gated WebSocket + session endpoints
│   ├── auth.py                  # Firebase token verification + demo bypass
│   ├── firestore_client.py      # Vehicle CRUD helpers
│   ├── vision.py                # Gemini Vision photo analysis
│   ├── seed_demo.py             # Seeds a demo vehicle in Firestore
│   ├── .env.example             # Copy to .env before running locally
│   ├── Dockerfile               # Multi-stage build; context is project root
│   ├── requirements.txt
│   └── agent/
│       ├── agent.py             # ADK root_agent (gemini-3.8-live, Aoede voice)
│       ├── system_prompt.py     # Language + behaviour instructions
│       └── tools/
│           ├── dispatch_roadside.py
│           ├── find_mechanic.py
│           ├── find_charger.py
│           ├── manual_lookup.py
│           ├── book_service.py
│           ├── file_claim.py
│           ├── select_vehicle.py
│           ├── simulate_workshop_call.py
│           └── google_places.py
├── frontend/
│   ├── index.html               # PWA shell
│   ├── app.js                   # WebSocket client, mic capture, orb visualizer
│   └── manifest.json
├── infra/
│   ├── deploy.sh                # Build + push + deploy to Cloud Run
│   ├── setup_cicd.sh            # Wire Cloud Build trigger
│   └── setup_alerts.sh          # Cloud Monitoring alerts
├── tests/
│   ├── test_auth.py
│   ├── test_tools.py
│   ├── test_ws.py
│   └── eval/cases.json          # 17 eval cases (Hinglish, Tanglish, English)
├── cloudbuild.yaml
├── DECISIONS.md
└── README.md
```

---

## Deploying to Cloud Run

### Option A — Cloud Build (recommended)

```bash
gcloud builds submit --config cloudbuild.yaml . --project=drivecare-v2
```

### Option B — Manual deploy

```bash
bash infra/deploy.sh
```

**Cloud Run settings applied by both paths:**
- Region: `us-central1` (required for Gemini Live API availability)
- Timeout: 3600 s (supports WebSocket sessions up to 15 min)
- Max instances: 1 (`InMemorySessionService` is not shared across replicas)
- `DEMO_MODE` is **not set** in production — users authenticate via Firebase phone OTP

**To enable Demo Mode temporarily** (e.g. for a judge demo):

```bash
gcloud run services update drivecare-relay \
  --update-env-vars=DEMO_MODE=true \
  --region=us-central1 --project=drivecare-v2

# Remove it after the demo:
gcloud run services update drivecare-relay \
  --remove-env-vars=DEMO_MODE \
  --region=us-central1 --project=drivecare-v2
```

---

## Running Tests

```bash
cd backend
source .venv/bin/activate
pip install -r ../tests/requirements.txt
pytest ../tests/ -v
```

---

## Language Support

DriveCare mirrors the caller's language automatically — no configuration needed:

- **English** → responds in English
- **Hinglish** (Hindi + English mix) → responds in Hinglish
- **Tanglish** (Tamil + English mix) → responds in Tanglish

Say *"speak in English"* at any time to switch to English for the rest of the session.

---

## Security Notes

- `DEMO_MODE=true` is enforced server-side only — the env var must be set on the server; the client token is rejected if the server flag is not set.
- Demo access requires a passphrase (`DEMO_PASSPHRASE`) checked with constant-time comparison — share it with judges out-of-band, never commit it to this repo.
- Firebase tokens are verified with `check_revoked=True` — revoked tokens are rejected immediately.
- Google Maps API key is read from an environment variable and never logged or returned to clients.
- All tool results and user messages are treated as untrusted input.
