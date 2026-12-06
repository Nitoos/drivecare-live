"""Seed Firestore with two demo vehicles for the judge demo account.

Run once after setup:
    cd backend
    python seed_demo.py
"""
import asyncio
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

from google.cloud import firestore

DEMO_UID = "demo-judge-001"

DEMO_VEHICLES = [
    {
        "vehicleId": "demo-nexon",
        "ownerUid": DEMO_UID,
        "make": "Tata",
        "model": "Nexon EV Max",
        "year": 2023,
        "vin": "MA1FT2NA1PW000001",
        "registrationNumber": "MH12AB1234",
        "ownerName": "Demo User",
        "ownerPhone": "+919999999999",
        "fuelType": "electric",
        "batteryCapacityKwh": 40.5,
        "insurance": {
            "provider": "HDFC ERGO",
            "policyNumber": "DEMO-INS-001",
            "expiresAt": "2025-12-31",
        },
        "lastServiceDate": "2024-06-15",
        "nextServiceDueDate": "2024-12-15",
        "mileageKm": 12500,
    },
    {
        "vehicleId": "demo-swift",
        "ownerUid": DEMO_UID,
        "make": "Maruti Suzuki",
        "model": "Swift ZXi",
        "year": 2021,
        "vin": "MA3ERLF1S00000002",
        "registrationNumber": "MH12CD5678",
        "ownerName": "Demo User",
        "ownerPhone": "+919999999999",
        "fuelType": "petrol",
        "insurance": {
            "provider": "New India Assurance",
            "policyNumber": "DEMO-INS-002",
            "expiresAt": "2025-09-30",
        },
        "lastServiceDate": "2024-03-10",
        "nextServiceDueDate": "2025-03-10",
        "mileageKm": 28400,
    },
]

DEMO_SERVICE_HISTORY = {
    "demo-nexon": [
        {"date": "2024-06-15", "type": "routine", "workshop": "Tata Motors Kurla", "mileageKm": 10000, "notes": "Battery health check: 97%. Software updated."},
        {"date": "2023-12-01", "type": "routine", "workshop": "Tata Motors Kurla", "mileageKm": 5000, "notes": "First service. All OK."},
    ],
    "demo-swift": [
        {"date": "2024-03-10", "type": "routine", "workshop": "Maruti Arena Andheri", "mileageKm": 25000, "notes": "Oil change, brake pad check. Front pads 60%."},
        {"date": "2023-09-05", "type": "tyre_rotation", "workshop": "Maruti Arena Andheri", "mileageKm": 20000, "notes": "Tyres rotated, pressure set to spec."},
    ],
}


async def seed():
    db = firestore.AsyncClient(project=os.getenv("GCP_PROJECT", "drivecare-v2"))
    for v in DEMO_VEHICLES:
        vid = v["vehicleId"]
        ref = db.collection("vehicles").document(vid)
        await ref.set(v)
        print(f"Seeded vehicle: {vid}")

        for record in DEMO_SERVICE_HISTORY.get(vid, []):
            await ref.collection("service_history").add(record)
        print(f"  Seeded {len(DEMO_SERVICE_HISTORY.get(vid, []))} service records for {vid}")


if __name__ == "__main__":
    asyncio.run(seed())
