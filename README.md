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
3. Enter the demo passphrase when prompted: **`BuildWithGemini`**
4. Allow microphone access when prompted
5. Click the mic button (or press **Space**) and start talking

**Keyboard shortcuts:** `Space` = toggle mic · `Esc` = end session

---

## What You Can Ask DriveCare

DriveCare understands natural speech — speak the way you normally would. No commands, no keywords. Below are the capabilities with example phrases in English, Hinglish, and Tanglish.

### Warning Lights & Manual Lookup

Ask about any dashboard warning light or owner manual question. DriveCare reads from the vehicle manual and explains what it means in plain language.

| English | Hinglish | Tanglish |
|---|---|---|
| "My engine warning light is on" | "Engine light aa rahi hai, kya karu?" | "Engine light vandhuchu, enna pannanum?" |
| "What does the tyre pressure light mean?" | "Tyre pressure wala light kya hota hai?" | "Tyre pressure light enna solluchu?" |
| "How often should I change the engine oil?" | "Engine oil kitne din mein change karna chahiye?" | "Engine oil evvalavu naalla maathanum?" |
| "What does the battery warning symbol mean?" | "Battery light aa rahi hai, kya problem hai?" | "Battery light vandhuchu, enna achu?" |

### Finding a Mechanic or Garage

DriveCare searches Google Maps for nearby repair shops, reads out the top results with ratings and distance, and can simulate calling a workshop on your behalf.

| English | Hinglish | Tanglish |
|---|---|---|
| "Find me a mechanic nearby" | "Paas mein mechanic dhundho" | "Paakathula mechanic irukka?" |
| "My car won't start, I need a garage" | "Gaadi start nahi ho rahi, garage chahiye" | "Car start agala, garage vennum" |
| "Find a tyre puncture shop near me" | "Tyre puncture wala dhundho" | "Tyre puncture shop paaru" |
| "Call the first mechanic" | "Pehle wale mechanic ko call karo" | "First mechanic-ku call pannu" |

### Roadside Assistance

DriveCare dispatches roadside help using your GPS location. It confirms the landmark before dispatching to make sure help goes to the right place.

| English | Hinglish | Tanglish |
|---|---|---|
| "I need roadside assistance" | "Roadside help chahiye" | "Roadside help vennum" |
| "My car broke down on the highway" | "Gaadi highway pe band ho gayi" | "Highway-la car break down aachu" |
| "I had an accident, please send help" | "Accident ho gaya, help bhejo" | "Accident aachu, help anuppu" |
| "I have a flat tyre, can't move" | "Tyre puncture ho gaya, gaadi nahi chal rahi" | "Tyre puncture, car move agala" |

### Service Booking

Book a service appointment at an authorised workshop. DriveCare proposes a slot, confirms the details with you, and returns a booking reference.

| English | Hinglish | Tanglish |
|---|---|---|
| "Book a service for my car" | "Service book karo" | "Service book pannu" |
| "Schedule the 10,000 km service" | "10,000 km service schedule karo" | "10,000 km service schedule pannu" |
| "I need an oil change appointment" | "Oil change ke liye appointment chahiye" | "Oil change appointment vennum" |
| "Book the next available slot at the workshop" | "Workshop mein next slot book karo" | "Workshop-la next slot book pannu" |

### Insurance Claims

Start an insurance claim after an accident. DriveCare collects the details, uses your GPS location, and returns a claim reference number.

| English | Hinglish | Tanglish |
|---|---|---|
| "File an insurance claim" | "Insurance claim karna hai" | "Insurance claim pannum" |
| "I had an accident, help me file a claim" | "Accident ho gaya, claim file karo" | "Accident aachu, claim file pannu" |
| "My car was damaged in a flood, what do I do?" | "Flood mein gaadi damage ho gayi" | "Flood-la car damage aachu" |

### EV Charging Stations

Find nearby EV charging stations with plug type, availability, and distance.

| English | Hinglish | Tanglish |
|---|---|---|
| "Find an EV charger near me" | "EV charger kahan hai?" | "EV charger paakathula irukka?" |
| "Where can I charge my Nexon EV?" | "Nexon EV charge karne ki jagah bata" | "Nexon EV charge pannura place sollu" |
| "Is there a fast charger nearby?" | "Fast charger nearby hai kya?" | "Fast charger paakathula irukka?" |

### Damage Photo Analysis

Upload a photo of vehicle damage from the camera button (📷). DriveCare uses Gemini Vision to assess severity and recommend next steps.

| English | Hinglish | Tanglish |
|---|---|---|
| *(after uploading)* "What's the damage?" | *(photo upload kar ke)* "Kitna damage hua?" | *(photo upload pannitu)* "Enna damage?" |
| "Is it safe to drive with this damage?" | "Kya gaadi drive kar sakte hain?" | "Drive panna safe-aa?" |
| "How serious is this scratch?" | "Yeh scratch kitna serious hai?" | "Scratch evvalavu serious?" |

### Language Switching

DriveCare automatically mirrors your language. You can also switch at any time:

- Say **"speak in English"** → switches to English for the rest of the session
- Say **"English mein bolo"** → switches to English
- Say **"English la pesungal"** → switches to English

---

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
