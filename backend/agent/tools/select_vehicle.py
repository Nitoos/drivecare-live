from google.adk.tools.tool_context import ToolContext


async def select_vehicle(vehicle_id: str, tool_context: ToolContext) -> dict:
    """Set the active vehicle for this session.

    Args:
        vehicle_id: The vehicleId of the vehicle to select (e.g. 'demo-nexon').

    Returns:
        Confirmation with vehicle summary, or an error listing available IDs.
    """
    vehicles: list[dict] = tool_context.state.get("vehicles", [])
    vehicle = next((v for v in vehicles if v.get("vehicleId") == vehicle_id), None)
    if not vehicle:
        available = [v.get("vehicleId") for v in vehicles]
        return {"error": f"Vehicle '{vehicle_id}' not found. Available: {available}"}
    tool_context.state["active_vehicle"] = vehicle
    return {
        "selected": True,
        "vehicle_id": vehicle_id,
        "make": vehicle.get("make"),
        "model": vehicle.get("model"),
        "year": vehicle.get("year"),
        "registration": vehicle.get("registrationNumber"),
        "fuel_type": vehicle.get("fuelType"),
        "mileage_km": vehicle.get("mileageKm"),
        "last_service_date": vehicle.get("lastServiceDate"),
        "next_service_due": vehicle.get("nextServiceDueDate"),
        "insurance_provider": vehicle.get("insurance", {}).get("provider"),
        "insurance_policy": vehicle.get("insurance", {}).get("policyNumber"),
        "insurance_expires": vehicle.get("insurance", {}).get("expiresAt"),
    }
