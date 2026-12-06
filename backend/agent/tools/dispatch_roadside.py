import os
import uuid
import datetime
from google.adk.tools.tool_context import ToolContext

_DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
_DEMO_LOCATION = {"lat": 12.9716, "lon": 77.5946}  # Bengaluru city centre


async def dispatch_roadside(
    issue_type: str,
    tool_context: ToolContext,
    location_description: str = "",
) -> dict:
    """Dispatch roadside assistance for a vehicle breakdown or emergency.

    Args:
        issue_type: Type of issue — 'flat_tyre', 'battery_dead', 'accident',
                    'engine_failure', or 'other'.
        location_description: Verbal location if GPS is unavailable
                               (e.g. 'near Kurla station'). Leave blank when
                               GPS coordinates are already in session state.

    Returns:
        A dict with ticket_id, eta_minutes, and technician details.
    """
    vehicle: dict = tool_context.state.get("active_vehicle") or {}
    gps: dict | None = tool_context.state.get("location")
    address: str | None = tool_context.state.get("address")

    if not gps and not address and _DEMO_MODE:
        gps = _DEMO_LOCATION

    if address:
        location_str = address
    elif gps:
        location_str = f"{gps['lat']:.4f},{gps['lon']:.4f} (GPS)"
    elif location_description:
        location_str = location_description
    else:
        location_str = "unknown"

    ticket_id = f"RSA-{uuid.uuid4().hex[:6].upper()}"
    eta = {
        "flat_tyre": 25,
        "battery_dead": 30,
        "accident": 20,
        "engine_failure": 35,
    }.get(issue_type, 30)

    return {
        "ticket_id": ticket_id,
        "status": "dispatched",
        "eta_minutes": eta,
        "technician": "Ramesh Kumar",
        "technician_phone": "+91-98765-00001",
        "vehicle_id": vehicle.get("vehicleId", "unknown"),
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip() or "unknown",
        "registration": vehicle.get("registrationNumber", "unknown"),
        "location": location_str,
        "issue_type": issue_type,
        "dispatched_at": datetime.datetime.utcnow().isoformat(),
    }
