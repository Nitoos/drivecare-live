import logging
import os

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

GCP_PROJECT     = os.getenv("GCP_PROJECT", "drivecare-v2")
VISION_LOCATION = os.getenv("LIVE_LOCATION", "us-central1")
VISION_MODEL    = os.getenv("VISION_MODEL", "gemini-3.5-flash-lite")

# Prefer a plain Gemini API key (ai.google.dev/aistudio) for vision calls.
# This avoids needing Vertex AI generateContent access on the project.
# Falls back to Vertex AI if GEMINI_API_KEY is not set.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

_PROMPT = """\
You are an expert vehicle mechanic and damage assessor working for an Indian roadside assistance app.
Analyse this vehicle photo carefully.

Provide a concise assessment covering:
1. What you see – name the specific component and describe the visible issue (crack, dent, fluid leak, warning light, tyre condition, etc.)
2. Severity – one of: Minor (cosmetic only) | Moderate (fix within weeks) | Severe (fix soon, affects safety) | Critical (stop driving, fix immediately)
3. DIY repair – can the owner safely do it themselves? If yes, give 2–3 practical steps. If no, state clearly why a professional is needed.
4. Mechanic type – what kind of workshop is needed? (tyre shop, body shop, general mechanic, auto-electrician, dealership service centre, etc.)
5. Rough cost – estimate in Indian Rupees (₹) if possible.

Rules:
- If the photo is not of a vehicle or the problem is unclear, say so honestly.
- Keep the response under 150 words — it will be read aloud by a voice assistant.
- Use plain prose, no bullet points or markdown."""


def _make_client() -> genai.Client:
    if GEMINI_API_KEY:
        return genai.Client(api_key=GEMINI_API_KEY)
    # Vertex AI fallback — requires aiplatform.endpoints.predict on the project.
    return genai.Client(vertexai=True, project=GCP_PROJECT, location=VISION_LOCATION)


async def analyze_vehicle_photo(
    image_bytes: bytes,
    mime_type: str,
    vehicle_context: str = "",
) -> dict:
    """Analyse a vehicle damage photo using Gemini vision. Returns {ok, analysis}."""
    try:
        client = _make_client()
        prompt_text = (f"Vehicle context: {vehicle_context}\n\n" + _PROMPT) if vehicle_context else _PROMPT

        response = await client.aio.models.generate_content(
            model=VISION_MODEL,
            contents=types.Content(
                role="user",
                parts=[
                    types.Part(inline_data=types.Blob(data=image_bytes, mime_type=mime_type)),
                    types.Part(text=prompt_text),
                ],
            ),
        )
        return {"ok": True, "analysis": response.text}
    except Exception:
        logger.exception("Vision analysis failed")
        return {"ok": False, "analysis": None}
