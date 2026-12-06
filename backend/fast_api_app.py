import asyncio
import base64
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load .env before importing agent (agent.py reads env vars at import time)
load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, File, Header, HTTPException, UploadFile, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent.agent import root_agent
from agent.tools.google_places import reverse_geocode_address
from auth import AuthError, verify_token
from firestore_client import get_user_vehicles, get_service_history
from vision import analyze_vehicle_photo

APP_NAME = "drivecare"

session_service = InMemorySessionService()
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)

app = FastAPI(title="DriveCare Live", version="1.0.0")

_CLOUD_RUN_ORIGIN = os.getenv("CLOUD_RUN_SERVICE_URL", "")
_ALLOWED_ORIGINS = [o for o in [_CLOUD_RUN_ORIGIN, "http://localhost:8080", "http://127.0.0.1:8080"] if o]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


async def _require_bearer(authorization: str | None) -> dict:
    """Verify an Authorization: Bearer <token> header. Raises HTTP 401 on failure."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        return await verify_token(authorization.removeprefix("Bearer "))
    except AuthError:
        raise HTTPException(status_code=401, detail="Authentication failed")


# --- Session management ---

@app.post("/apps/{app_name}/users/{user_id}/sessions")
async def create_session(
    app_name: str,
    user_id: str,
    authorization: str | None = Header(default=None),
):
    # Verify caller identity; ignore the path user_id to prevent IDOR.
    user = await _require_bearer(authorization)
    verified_uid = user["uid"]

    # Pre-load the user's vehicles into session state so tools have them immediately.
    try:
        vehicles = await get_user_vehicles(verified_uid)
    except Exception:
        logger.warning("Could not fetch vehicles for %s — starting with empty list", verified_uid)
        vehicles = []

    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=verified_uid,
        state={
            "vehicles": vehicles,
            # active_vehicle is set by select_vehicle tool once the user picks one.
            "active_vehicle": vehicles[0] if len(vehicles) == 1 else None,
            "location": None,
            "service_history": [],
        },
    )
    return {"id": session.id, "user_id": verified_uid, "vehicle_count": len(vehicles)}


@app.get("/health")
async def health():
    return {"status": "ok", "app": APP_NAME}


_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic"}
_MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


@app.post("/analyze-photo")
async def analyze_photo(
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
    session_id: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
):
    """Analyse a vehicle damage photo with Gemini vision and return a text assessment."""
    user = await _require_bearer(authorization)

    mime = (file.content_type or "image/jpeg").split(";")[0].strip()
    if mime not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported image type: {mime}")

    image_bytes = await file.read()
    if len(image_bytes) > _MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image too large (max 10 MB)")

    # Enrich analysis with vehicle context from the active session if available.
    vehicle_context = ""
    if session_id and user_id and user["uid"] == user_id:
        try:
            existing = await session_service.get_session(APP_NAME, user["uid"], session_id)
            if existing:
                v = existing.state.get("active_vehicle") or {}
                parts = [v.get("make", ""), v.get("model", ""), str(v.get("year", ""))]
                vehicle_context = " ".join(p for p in parts if p).strip()
        except Exception:
            pass

    result = await analyze_vehicle_photo(image_bytes, mime, vehicle_context)
    if not result["ok"]:
        raise HTTPException(status_code=502, detail="Vision analysis unavailable")
    return {"analysis": result["analysis"]}


# --- Auth-gated WebSocket (/ws) ---
# Token is NOT passed in the URL (would leak into server logs and browser history).
# Instead the first WebSocket frame must be: {"auth": {"token": "<firebase_token>"}}

@app.websocket("/ws")
async def websocket_handler(
    websocket: WebSocket,
    session_id: str = Query(...),
    user_id: str = Query(...),
):
    await websocket.accept()

    # First frame must be the auth frame — 10 s timeout.
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=10.0)
        frame = json.loads(raw)
        if "auth" not in frame:
            await websocket.close(code=4001, reason="Authentication required")
            return
        user = await verify_token(frame["auth"].get("token", ""))
    except (AuthError, asyncio.TimeoutError, Exception):
        await websocket.close(code=4001, reason="Authentication failed")
        return

    # Ownership check: verified uid must match the user_id query param.
    if user["uid"] != user_id:
        await websocket.close(code=4001, reason="Authentication failed")
        return

    # Session ownership: refuse if the session was not created for this user.
    existing = await session_service.get_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    if existing is None:
        await websocket.close(code=4004, reason="Session not found")
        return

    # Auth OK — send ack then start live stream.
    await websocket.send_text(json.dumps({"authOk": True}))

    queue = LiveRequestQueue()
    run_config = RunConfig(
        response_modalities=["AUDIO"],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(),
    )

    async def _receive():
        """Read frames from the browser and push them into the LiveRequestQueue."""
        try:
            while True:
                raw = await websocket.receive_text()
                frame = json.loads(raw)

                if frame.get("close"):
                    queue.close()
                    break

                # Location frame — update session state silently, don't forward to Gemini.
                if "location" in frame:
                    loc = frame["location"]
                    if isinstance(loc, dict) and "lat" in loc and "lon" in loc:
                        lat, lon = float(loc["lat"]), float(loc["lon"])
                        import math
                        if (math.isnan(lat) or math.isinf(lat) or not (-90 <= lat <= 90) or
                                math.isnan(lon) or math.isinf(lon) or not (-180 <= lon <= 180)):
                            continue
                        existing.state["location"] = {"lat": lat, "lon": lon}
                        # Reverse geocode for human-readable address (best-effort).
                        try:
                            address = await reverse_geocode_address(lat, lon)
                            if isinstance(address, str):
                                existing.state["address"] = address
                                # Push the address into the live conversation as a
                                # model turn so the agent treats it as known context
                                # even if the user spoke before geocoding finished.
                                queue.send_content(
                                    types.Content(
                                        role="user",
                                        parts=[types.Part(text=(
                                            f"[SYSTEM LOCATION UPDATE: GPS coordinates received. "
                                            f"session.location = {{lat: {lat}, lon: {lon}}}. "
                                            f"session.address = \"{address}\". "
                                            "Location IS available. All location-based tools (find_mechanic, find_charger, dispatch_roadside) will work. "
                                            "If the caller asks where they are, say: you are currently near " + address + ". "
                                            "Do not announce this update unprompted.]"
                                        ))],
                                    )
                                )
                        except Exception:
                            pass
                    continue

                if "blob" in frame:
                    b = frame["blob"]
                    raw_b64 = b.get("data", "")
                    if len(raw_b64) > 2 * 1024 * 1024:  # ~1.5 MB decoded max
                        continue
                    mime = b.get("mimeType", "audio/pcm;rate=16000")
                    if mime not in {"audio/pcm;rate=16000", "audio/pcm"}:
                        continue
                    data = base64.b64decode(raw_b64)
                    queue.send_realtime(types.Blob(mime_type=mime, data=data))

                elif "content" in frame:
                    c = frame["content"]
                    parts = [
                        types.Part(text=p["text"])
                        for p in c.get("parts", [])
                        if "text" in p
                    ]
                    if parts:
                        # Always force role="user" — clients must never inject model-role turns.
                        queue.send_content(
                            types.Content(role="user", parts=parts)
                        )

                elif "activity_start" in frame:
                    queue.send_activity_start()

                elif "activity_end" in frame:
                    queue.send_activity_end()

        except WebSocketDisconnect:
            queue.close()
        except Exception:
            queue.close()

    async def _send():
        """Stream ADK events to the browser."""
        try:
            async for event in runner.run_live(
                user_id=user_id,
                session_id=session_id,
                live_request_queue=queue,
                run_config=run_config,
            ):
                try:
                    await websocket.send_text(
                        event.model_dump_json(exclude_none=True, by_alias=True)
                    )
                except Exception:
                    break
        except Exception as exc:
            # Full traceback stays server-side only — never echoed to the client.
            logger.exception("run_live failed for user=%s session=%s", user_id, session_id)
            try:
                await websocket.send_text(json.dumps({"errorMessage": "Assistant unavailable. Check server logs.", "serverError": True}))
            except Exception:
                pass

    await asyncio.gather(_receive(), _send())


# Silence Chrome DevTools probe — prevents noisy 404 in logs
@app.get("/.well-known/appspecific/com.chrome.devtools.json")
async def chrome_devtools():
    return {}


# --- Serve PWA frontend (must be last — catch-all) ---

_frontend = Path(__file__).parent.parent / "frontend"
if _frontend.exists():
    app.mount("/", StaticFiles(directory=str(_frontend), html=True), name="static")
