import os
from google.adk.agents import Agent
from google.adk.models import Gemini
from google.genai import types

from .system_prompt import SYSTEM_PROMPT
from .tools import (
    dispatch_roadside, find_charger, find_mechanic,
    manual_lookup, book_service, file_claim,
    select_vehicle, simulate_workshop_call,
)

MODEL = os.getenv("LIVE_MODEL", "gemini-3.8-live")
LIVE_LOCATION = os.getenv("LIVE_LOCATION", "us-central1")
GCP_PROJECT = os.getenv("GCP_PROJECT", "drivecare-v2")

root_agent = Agent(
    name="drivecare",
    model=Gemini(
        model=MODEL,
        # vertexai=True required — gemini-3.8-live is a Vertex AI Live model.
        # Without it genai.Client defaults to the Gemini Developer API, which
        # rejects project/location params with "Gemini API does not support
        # project/location."
        client_kwargs={
            "vertexai": True,
            "project": GCP_PROJECT,
            "location": LIVE_LOCATION,
        },
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
            ),
            # language_code is a hint; gemini-3.8-live infers the actual language
            # from the conversation. The system prompt drives the language choice.
            language_code="en-IN",
        ),
    ),
    instruction=SYSTEM_PROMPT,
    tools=[
        select_vehicle,
        dispatch_roadside,
        find_charger,
        find_mechanic,
        manual_lookup,
        book_service,
        file_claim,
        simulate_workshop_call,
    ],
)
