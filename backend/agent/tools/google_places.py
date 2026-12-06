"""Thin async wrapper around the Google Places and Geocoding APIs."""
import math
import os

import httpx

MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")

_PLACES_URL = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"

# Indian states → language hint
_TANGLISH_STATES = {"Tamil Nadu", "Puducherry", "Pondicherry"}
_HINGLISH_STATES = {
    "Maharashtra", "Delhi", "Uttar Pradesh", "Rajasthan", "Haryana",
    "Punjab", "Madhya Pradesh", "Gujarat", "Bihar", "Jharkhand",
    "Uttarakhand", "Himachal Pradesh", "Chandigarh", "Goa",
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


async def nearby_places(
    lat: float,
    lon: float,
    place_type: str,
    radius_m: int = 5000,
    keyword: str = "",
) -> list[dict]:
    """Return up to 5 nearby places of the given type, sorted by distance."""
    if not MAPS_API_KEY:
        return []
    params: dict = {
        "location": f"{lat},{lon}",
        "radius": radius_m,
        "type": place_type,
        "key": MAPS_API_KEY,
    }
    if keyword:
        params["keyword"] = keyword

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(_PLACES_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    results = []
    for p in data.get("results", [])[:5]:
        ploc = p.get("geometry", {}).get("location", {})
        dist_km = None
        if ploc.get("lat") and ploc.get("lng"):
            dist_km = round(_haversine_km(lat, lon, ploc["lat"], ploc["lng"]), 1)
        results.append({
            "name": p.get("name"),
            "rating": p.get("rating"),
            "user_ratings_total": p.get("user_ratings_total"),
            "address": p.get("vicinity"),
            "distance_km": dist_km,
            "open_now": p.get("opening_hours", {}).get("open_now"),
            "place_id": p.get("place_id"),
        })

    results.sort(key=lambda x: x.get("distance_km") or 999)
    return results


async def reverse_geocode_state(lat: float, lon: float) -> str | None:
    """Return the Indian state name for the given coordinates, or None."""
    if not MAPS_API_KEY:
        return None
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            _GEOCODE_URL,
            params={"latlng": f"{lat},{lon}", "key": MAPS_API_KEY},
        )
        resp.raise_for_status()
        data = resp.json()

    for result in data.get("results", []):
        for component in result.get("address_components", []):
            if "administrative_area_level_1" in component.get("types", []):
                return component.get("long_name")
    return None


async def reverse_geocode_address(lat: float, lon: float) -> str | None:
    """Return a human-readable street address for the given coordinates, or None.

    Tries to return the most specific result (street address > neighbourhood >
    locality). Falls back to the first formatted_address in the response.
    """
    if not MAPS_API_KEY:
        return None
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            _GEOCODE_URL,
            params={"latlng": f"{lat},{lon}", "key": MAPS_API_KEY},
        )
        resp.raise_for_status()
        data = resp.json()

    results = data.get("results", [])
    if not results:
        return None

    # Prefer the most specific result type in this order.
    _preferred = (
        "street_address",
        "premise",
        "sublocality_level_1",
        "neighborhood",
        "locality",
        "sublocality",
    )
    for preferred_type in _preferred:
        for result in results:
            if preferred_type in result.get("types", []):
                return result.get("formatted_address")

    # Fallback: first result's formatted address.
    return results[0].get("formatted_address")


def state_to_language_hint(state: str | None) -> str:
    if state in _TANGLISH_STATES:
        return "tanglish"
    if state in _HINGLISH_STATES:
        return "hinglish"
    # Default for other Indian states or unknown
    return "hinglish"
