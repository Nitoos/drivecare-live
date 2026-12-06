import pytest

from agent.tools import (
    dispatch_roadside,
    find_charger,
    manual_lookup,
    book_service,
    file_claim,
)

pytestmark = pytest.mark.asyncio


# ── dispatch_roadside ─────────────────────────────────────────────────────────

async def test_dispatch_roadside_returns_ticket_id():
    result = await dispatch_roadside(
        vehicle_id="demo-nexon", location="Mumbai", issue_type="flat_tyre"
    )
    for key in ("ticket_id", "status", "eta_minutes", "technician"):
        assert key in result, f"Missing key: {key}"
    assert result["status"] == "dispatched"
    assert result["ticket_id"].startswith("RSA-")


async def test_dispatch_roadside_eta_by_type():
    accident = await dispatch_roadside(
        vehicle_id="demo-nexon", location="Mumbai", issue_type="accident"
    )
    assert accident["eta_minutes"] == 20

    engine = await dispatch_roadside(
        vehicle_id="demo-nexon", location="Mumbai", issue_type="engine_failure"
    )
    assert engine["eta_minutes"] == 35


async def test_dispatch_roadside_echoes_inputs():
    result = await dispatch_roadside(
        vehicle_id="V123", location="Chennai", issue_type="battery_dead"
    )
    assert result["vehicle_id"] == "V123"
    assert result["location"] == "Chennai"


# ── find_charger ──────────────────────────────────────────────────────────────

async def test_find_charger_returns_list():
    result = await find_charger(location="Kurla", range_km=10)
    assert "chargers" in result
    assert len(result["chargers"]) >= 1


async def test_find_charger_charger_has_required_fields():
    result = await find_charger(location="Kurla", range_km=10)
    for charger in result["chargers"]:
        for key in ("name", "distance_km", "slots_available", "connector_types", "price_per_unit", "address"):
            assert key in charger, f"Charger missing key: {key}"


async def test_find_charger_default_range():
    result = await find_charger(location="Delhi")
    assert result["range_km"] == 10


# ── manual_lookup ─────────────────────────────────────────────────────────────

async def test_manual_lookup_engine_light():
    result = await manual_lookup(vehicle_id="demo-nexon", topic="engine_light")
    assert "excerpt" in result
    assert len(result["excerpt"]) > 20
    assert "source" in result


async def test_manual_lookup_known_topics():
    for topic in ("tyre_pressure", "battery", "service_schedule"):
        result = await manual_lookup(vehicle_id="demo-nexon", topic=topic)
        assert result["excerpt"] != ""
        assert "default" not in result["excerpt"].lower(), (
            f"Topic '{topic}' returned the default stub — add a dedicated entry"
        )


async def test_manual_lookup_unknown_topic_returns_default():
    result = await manual_lookup(vehicle_id="demo-nexon", topic="xyz_unknown_topic_999")
    assert "excerpt" in result
    assert len(result["excerpt"]) > 10


# ── book_service ──────────────────────────────────────────────────────────────

async def test_book_service_returns_booking_id():
    result = await book_service(
        vehicle_id="demo-nexon", service_type="routine", preferred_date="2026-12-15"
    )
    for key in ("booking_id", "status", "workshop", "confirmed_date"):
        assert key in result, f"Missing key: {key}"
    assert result["status"] == "confirmed"
    assert result["booking_id"].startswith("B-")


async def test_book_service_echoes_service_type():
    result = await book_service(
        vehicle_id="demo-nexon", service_type="brake_check", preferred_date="2026-12-20"
    )
    assert result["service_type"] == "brake_check"


async def test_book_service_echoes_date():
    result = await book_service(
        vehicle_id="demo-nexon", service_type="routine", preferred_date="next Monday"
    )
    assert result["confirmed_date"] == "next Monday"


# ── file_claim ────────────────────────────────────────────────────────────────

async def test_file_claim_returns_claim_id():
    result = await file_claim(vehicle_id="demo-nexon", incident_type="collision")
    for key in ("claim_id", "status", "insurer", "next_steps"):
        assert key in result, f"Missing key: {key}"
    assert result["status"] == "submitted"
    assert result["claim_id"].startswith("CLM-")


async def test_file_claim_no_photo_ok():
    result = await file_claim(vehicle_id="V1", incident_type="flood", photo_url="")
    assert "claim_id" in result


async def test_file_claim_includes_claim_id_in_next_steps():
    result = await file_claim(vehicle_id="V1", incident_type="theft")
    assert result["claim_id"] in result["next_steps"]
