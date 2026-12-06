import os
from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

_db: firestore.AsyncClient | None = None


def _get_db() -> firestore.AsyncClient:
    global _db
    if _db is None:
        _db = firestore.AsyncClient(project=os.getenv("GCP_PROJECT", "drivecare-v2"))
    return _db


async def get_vehicle(vehicle_id: str) -> dict | None:
    """Return the vehicle profile document, or None if not found."""
    db = _get_db()
    doc = await db.collection("vehicles").document(vehicle_id).get()
    return doc.to_dict() if doc.exists else None


async def get_user_vehicles(uid: str) -> list[dict]:
    """Return all vehicles whose ownerUid matches uid, up to 10."""
    db = _get_db()
    docs = db.collection("vehicles").where(filter=FieldFilter("ownerUid", "==", uid)).limit(10)
    result = []
    async for d in docs.stream():
        v = d.to_dict()
        v.setdefault("vehicleId", d.id)
        result.append(v)
    return result


async def get_service_history(vehicle_id: str) -> list[dict]:
    """Return up to 10 most recent service records for the vehicle."""
    db = _get_db()
    docs = (
        db.collection("vehicles")
        .document(vehicle_id)
        .collection("service_history")
        .order_by("date", direction=firestore.Query.DESCENDING)
        .limit(10)
    )
    return [d.to_dict() async for d in docs.stream()]


async def create_claim(vehicle_id: str, claim_data: dict) -> str:
    """Write a claim document and return its Firestore document ID."""
    db = _get_db()
    ref = db.collection("vehicles").document(vehicle_id).collection("claims").document()
    await ref.set(claim_data)
    return ref.id
