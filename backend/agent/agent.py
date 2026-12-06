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
            # en-IN hint helps ASR favour Indian English phonemes and Indian
            # accent — improves recognition of Tanglish and Hinglish speech.
            language_code="en-IN",
        ),
        # Tune VAD for natural Indian conversation: shorter silence window
        # so the AI responds quickly after the caller pauses, and low
        # end-of-speech sensitivity to catch trailing Tamil/Hindi syllables.
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                disabled=False,
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
                silence_duration_ms=600,
                prefix_padding_ms=200,
            ),
            turn_coverage=types.TurnCoverage.TURN_INCLUDES_ALL_INPUT,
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
