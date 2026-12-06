import uuid
import datetime
from google.adk.tools.tool_context import ToolContext


async def file_claim(
    incident_type: str,
    tool_context: ToolContext,
    incident_description: str = "",
) -> dict:
    """File an insurance claim for a vehicle incident.

    Args:
        incident_type: Type of incident — 'collision', 'theft', 'flood',
                       'fire', or 'vandalism'.
        incident_description: Brief description of what happened (optional).

    Returns:
        A dict with claim_id, status, insurer contact, and next steps.
    """
    vehicle: dict = tool_context.state.get("active_vehicle") or {}
    gps: dict | None = tool_context.state.get("location")
    insurance = vehicle.get("insurance", {})

    claim_id = f"CLM-{uuid.uuid4().hex[:6].upper()}"
    location_str = (
        f"{gps['lat']:.4f},{gps['lon']:.4f}" if gps else "not recorded"
    )

    return {
        "claim_id": claim_id,
        "status": "submitted",
        "vehicle_id": vehicle.get("vehicleId", "unknown"),
        "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip() or "unknown",
        "registration": vehicle.get("registrationNumber", "unknown"),
        "incident_type": incident_type,
        "incident_description": incident_description,
        "incident_location": location_str,
        "insurer": insurance.get("provider", "HDFC ERGO General Insurance"),
        "policy_number": insurance.get("policyNumber", "unknown"),
        "surveyor_contact": "+91-1800-266-0700",
        "next_steps": (
            f"A surveyor will contact you within 24 hours. "
            f"Keep the vehicle in its current condition until inspection. "
            f"Your claim reference is {claim_id}."
        ),
        "filed_at": datetime.datetime.utcnow().isoformat(),
    }
