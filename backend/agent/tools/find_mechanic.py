import os
from google.adk.tools.tool_context import ToolContext
from .google_places import MAPS_API_KEY, nearby_places

_DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
_DEMO_LOCATION = {"lat": 12.9716, "lon": 77.5946}  # Bengaluru city centre

_STUB_MECHANICS = [
    {
        "name": "Rahul Auto Workshop",
        "distance_km": 0.9,
        "rating": 4.5,
        "user_ratings_total": 212,
        "open_now": True,
        "address": "Shop 4, Gandhi Nagar, Near SBI ATM",
    },
    {
        "name": "Authorized Tata Motors Service — Chembur",
        "distance_km": 2.1,
        "rating": 4.3,
        "user_ratings_total": 589,
        "open_now": True,
        "address": "Eastern Express Highway, Chembur East 400071",
    },
    {
        "name": "FastFix Garage",
        "distance_km": 3.5,
        "rating": 4.1,
        "user_ratings_total": 94,
        "open_now": False,
        "address": "15/B Nehru Road, Kurla 400070",
    },
]


async def find_mechanic(
    tool_context: ToolContext,
    issue_type: str = "",
    range_km: int = 10,
) -> dict:
    """Find nearby car repair workshops or mechanics using the caller's GPS location.

    Args:
        issue_type: Brief description of the problem (e.g. "flat tyre", "battery dead").
                    Used as a keyword hint for the Places search.
        range_km: Search radius in kilometres (default 10).

    Returns:
        A dict with a list of nearby mechanics sorted by distance, with ratings.
    """
    gps: dict | None = tool_context.state.get("location")
    vehicle: dict = tool_context.state.get("active_vehicle") or {}

    if not gps:
        if _DEMO_MODE:
            gps = _DEMO_LOCATION
        else:
            return {"error": "Location not available. Please share your location or describe where you are."}

    if MAPS_API_KEY:
        mechanics = await nearby_places(
            gps["lat"], gps["lon"],
            place_type="car_repair",
            radius_m=range_km * 1000,
            keyword=issue_type or "",
        )
    else:
        mechanics = _STUB_MECHANICS

    return {
        "searched_from": f"{gps['lat']:.4f},{gps['lon']:.4f}",
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip() or "your vehicle",
        "issue_type": issue_type or "general repair",
        "range_km": range_km,
        "mechanics": mechanics,
        "source": "Google Maps" if MAPS_API_KEY else "demo data",
    }
