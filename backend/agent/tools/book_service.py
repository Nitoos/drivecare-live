import uuid
import datetime
from google.adk.tools.tool_context import ToolContext


async def book_service(
    service_type: str,
    preferred_date: str,
    tool_context: ToolContext,
) -> dict:
    """Book a vehicle service appointment at an authorised workshop.

    Args:
        service_type: Type of service — 'routine', 'brake_check',
                      'battery_diagnostic', 'tyre_rotation', or 'other'.
        preferred_date: Preferred date in YYYY-MM-DD format or natural
                        language like 'next Monday'.

    Returns:
        A dict with booking_id, workshop, confirmed date, and time slot.
    """
    vehicle: dict = tool_context.state.get("active_vehicle") or {}
    booking_id = f"B-{uuid.uuid4().hex[:5].upper()}"

    # Pick workshop based on make (stub)
    make = vehicle.get("make", "").lower()
    if "tata" in make:
        workshop = "Tata Motors Authorised Service — Kurla"
        workshop_address = "LBS Marg, Kurla West, Mumbai 400070"
        workshop_phone = "+91-22-6789-0001"
    elif "maruti" in make or "suzuki" in make:
        workshop = "Maruti Suzuki ARENA Service — Andheri"
        workshop_address = "Veera Desai Road, Andheri West, Mumbai 400053"
        workshop_phone = "+91-22-6789-0002"
    else:
        workshop = "Multi-Brand Authorised Service Centre — Kurla"
        workshop_address = "LBS Marg, Kurla West, Mumbai 400070"
        workshop_phone = "+91-22-6789-0003"

    return {
        "booking_id": booking_id,
        "status": "confirmed",
        "vehicle_id": vehicle.get("vehicleId", "unknown"),
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip() or "unknown",
        "registration": vehicle.get("registrationNumber", "unknown"),
        "service_type": service_type,
        "workshop": workshop,
        "workshop_address": workshop_address,
        "workshop_phone": workshop_phone,
        "confirmed_date": preferred_date,
        "time_slot": "10:00 AM – 1:00 PM",
        "estimated_duration_hours": 3,
        "booked_at": datetime.datetime.utcnow().isoformat(),
    }
