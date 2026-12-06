from google.adk.tools.tool_context import ToolContext

_SCRIPTS: dict[str, dict[str, str]] = {
    "hinglish": {
        "greeting": "Namaste! Yeh {workshop} bol raha hai. Main aapki kaise madad kar sakta hoon?",
        "vehicle_confirm": "Aapki {make} {model} ke liye appointment chahiye?",
        "slot_offer": "Kal subah nau baje ka slot available hai. Theek rahega?",
        "booking_confirm": "Perfect! Aapka naam aur registration number note kar lete hain.",
        "closing": "Dhanyavaad! Appointment confirm ho gayi. Koi problem ho toh call karein.",
    },
    "tanglish": {
        "greeting": "Vanakkam! Inga {workshop} pesuraanga. Ungalukku enna help vennum?",
        "vehicle_confirm": "Ungal {make} {model}-kku appointment venaama?",
        "slot_offer": "Naalaikki kaalailaa ombadhu manikku slot irukku. Sari-ya irukkuma?",
        "booking_confirm": "Sari! Ungal peyar matrum registration number sollunga.",
        "closing": "Nandri! Appointment confirm aagidichi. Yaaraavadhu problem irundhaa call pannunga.",
    },
    "english": {
        "greeting": "Hello! This is {workshop}. How can I help you?",
        "vehicle_confirm": "You need an appointment for your {make} {model}?",
        "slot_offer": "We have a slot available tomorrow at nine AM. Would that work for you?",
        "booking_confirm": "Great! Could I have your name and registration number please?",
        "closing": "Thank you! Your appointment is confirmed. Call us if anything comes up.",
    },
}


def _lang_key(hint: str) -> str:
    if hint == "tanglish":
        return "tanglish"
    if hint in ("hinglish", "hindi"):
        return "hinglish"
    return "english"


async def simulate_workshop_call(
    workshop_name: str,
    tool_context: ToolContext,
    purpose: str = "service booking",
) -> dict:
    """Simulate a call to a nearby workshop on behalf of the user.

    Generates a realistic call script in the user's detected language so the agent
    can narrate the call interaction aloud, making the experience feel live.

    Args:
        workshop_name: Name of the workshop to call.
        purpose: Reason for the call (e.g. "service booking", "tyre change", "battery replacement").

    Returns:
        A dict with a scripted call dialogue the agent should speak aloud.
    """
    vehicle: dict = tool_context.state.get("active_vehicle") or {}
    language_hint: str = tool_context.state.get("language_hint", "hinglish")

    lang = _lang_key(language_hint)
    script = _SCRIPTS[lang]

    make = vehicle.get("make", "your car")
    model = vehicle.get("model", "")

    dialogue = {
        "step_1_greeting": script["greeting"].format(workshop=workshop_name),
        "step_2_your_request": f"User asks for: {purpose}",
        "step_3_vehicle_confirm": script["vehicle_confirm"].format(make=make, model=model),
        "step_4_slot_offer": script["slot_offer"],
        "step_5_booking_confirm": script["booking_confirm"],
        "step_6_closing": script["closing"],
    }

    return {
        "simulated": True,
        "workshop": workshop_name,
        "language": lang,
        "purpose": purpose,
        "vehicle": f"{make} {model}".strip(),
        "dialogue": dialogue,
        "note": "This is a simulated call for demonstration. In production, integrate with a real telephony API.",
    }
