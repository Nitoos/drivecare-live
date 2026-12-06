import os
from google.adk.tools.tool_context import ToolContext
from .google_places import MAPS_API_KEY, nearby_places

_DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
_DEMO_LOCATION = {"lat": 12.9716, "lon": 77.5946}  # Bengaluru city centre

_STUB_CHARGERS = [
    {
        "name": "Tata Power EZ Charge — Phoenix Mall",
        "distance_km": 1.2,
        "rating": 4.2,
        "open_now": True,
        "address": "LBS Marg, Kurla West, Mumbai 400070",
    },
    {
        "name": "Ather Grid — Kurla Station",
        "distance_km": 2.4,
        "rating": 4.0,
        "open_now": True,
        "address": "CST Road, Kurla, Mumbai 400070",
    },
    {
        "name": "BPCL EV Point — Chembur",
        "distance_km": 4.8,
        "rating": 3.8,
        "open_now": True,
        "address": "Eastern Express Highway, Chembur 400071",
    },
]


async def find_charger(
    tool_context: ToolContext,
    range_km: int = 10,
) -> dict:
    """Find nearby EV charging stations using the caller's GPS location.

    Args:
        range_km: Search radius in kilometres (default 10).

    Returns:
        A dict with a list of nearby charging stations sorted by distance.
    """
    gps: dict | None = tool_context.state.get("location")
    vehicle: dict = tool_context.state.get("active_vehicle") or {}

    if not gps:
        if _DEMO_MODE:
            gps = _DEMO_LOCATION
        else:
            return {"error": "Location not available. Please share your location or describe where you are."}

    if MAPS_API_KEY:
        chargers = await nearby_places(
            gps["lat"], gps["lon"],
            place_type="electric_vehicle_charging_station",
            radius_m=range_km * 1000,
        )
    else:
        chargers = _STUB_CHARGERS

    return {
        "searched_from": f"{gps['lat']:.4f},{gps['lon']:.4f}",
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip() or "EV",
        "range_km": range_km,
        "chargers": chargers,
        "source": "Google Maps" if MAPS_API_KEY else "demo data",
    }
