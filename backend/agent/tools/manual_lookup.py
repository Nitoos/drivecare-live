from google.adk.tools.tool_context import ToolContext

_MANUAL_STUBS = {
    "engine_light": (
        "The engine warning light can indicate several things. "
        "A solid orange light usually means a minor issue like a loose fuel cap or minor sensor fault — "
        "safe to drive to a service centre. A flashing orange light means a more serious engine or motor fault — "
        "reduce speed and visit a service centre soon. A red engine light means stop the vehicle safely "
        "and call roadside assistance immediately."
    ),
    "tyre_pressure": (
        "The recommended tyre pressure is 36 PSI for the front tyres and 38 PSI for the rear. "
        "Check cold pressure — before driving more than 2 kilometres. The TPMS warning light looks like a "
        "flat tyre cross-section with an exclamation mark."
    ),
    "battery": (
        "The EV has a lithium-ion battery pack. Full charge takes about 8 to 9 hours on a "
        "7.2 kW AC home charger. A DC fast charger charges from 0 to 80 percent in about 60 minutes. "
        "The recommended charge window for daily use is 20 to 80 percent to extend battery life."
    ),
    "service_schedule": (
        "The first service is at 5,000 kilometres or 3 months, whichever comes first. "
        "Subsequent services are every 10,000 kilometres or 12 months. The service includes brake inspection, "
        "battery health check, software update, and fluid top-up."
    ),
    "default": (
        "I found some information in your owner manual about that topic. "
        "The manual recommends visiting an authorised service centre for a detailed diagnosis. "
        "Shall I book a service appointment for you?"
    ),
}


async def manual_lookup(topic: str, tool_context: ToolContext) -> dict:
    """Look up information from the vehicle owner manual.

    Args:
        topic: The topic to look up — e.g. 'engine_light', 'tyre_pressure',
               'battery', 'service_schedule'.

    Returns:
        A dict with the manual excerpt text and vehicle context.
    """
    vehicle: dict = tool_context.state.get("active_vehicle") or {}
    service_history: list = tool_context.state.get("service_history", [])

    topic_lower = topic.lower().replace(" ", "_")
    text = _MANUAL_STUBS["default"]
    for key in _MANUAL_STUBS:
        if key in topic_lower or topic_lower in key:
            text = _MANUAL_STUBS[key]
            break

    result = {
        "vehicle_id": vehicle.get("vehicleId", "unknown"),
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')} {vehicle.get('year', '')}".strip(),
        "topic": topic,
        "source": f"{vehicle.get('make', 'Vehicle')} {vehicle.get('model', '')} Owner Manual",
        "excerpt": text,
    }

    # Surface relevant service history context
    if service_history and "service" in topic_lower:
        result["last_service"] = service_history[0] if service_history else None

    return result
