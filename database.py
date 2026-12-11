"""Supabase client and persistence helpers for travel itineraries."""

import os
from typing import Any, Optional

from supabase import Client, create_client

try:
    from .schemas import ItineraryData, ItineraryRequest, SavedItinerary
except ImportError:
    from schemas import ItineraryData, ItineraryRequest, SavedItinerary

ITINERARIES_TABLE = "itineraries"


class DatabaseError(Exception):
    """Raised when a Supabase database operation fails."""


class DatabaseConfigurationError(DatabaseError):
    """Raised when required Supabase environment variables are missing."""


def get_supabase_client() -> Client:
    """Create a Supabase client from SUPABASE_URL and SUPABASE_KEY."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise DatabaseConfigurationError(
            "SUPABASE_URL and SUPABASE_KEY environment variables must be set."
        )
    return create_client(url, key)


def _row_to_saved_itinerary(row: dict[str, Any]) -> SavedItinerary:
    """Convert a Supabase `itineraries` row into a SavedItinerary model."""
    raw_itinerary = row.get("itinerary")
    if isinstance(raw_itinerary, dict):
        itinerary_payload = dict(raw_itinerary)
    else:
        itinerary_payload = {}

    itinerary_payload.setdefault("destination", row["destination"])
    itinerary_payload.setdefault("days", row["days"])
    itinerary_payload.setdefault("total_budget", float(row["budget"]))
    itinerary_payload.setdefault("travel_style", row["travel_style"])
    itinerary_payload.setdefault("interests", row.get("interests") or [])
    if "budget_split" not in itinerary_payload and "budget_split" in row:
        itinerary_payload["budget_split"] = row["budget_split"]
    if "day_wise_plan" not in itinerary_payload and "day_wise_plan" in row:
        itinerary_payload["day_wise_plan"] = row["day_wise_plan"]

    itinerary = ItineraryData.model_validate(itinerary_payload)

    return SavedItinerary(
        id=str(row["id"]) if row.get("id") is not None else None,
        created_at=row.get("created_at"),
        destination=row["destination"],
        days=int(row["days"]),
        budget=float(row["budget"]),
        travel_style=row["travel_style"],
        interests=list(row.get("interests") or itinerary.interests),
        budget_split=itinerary.budget_split,
        day_wise_plan=itinerary.day_wise_plan,
        itinerary=itinerary,
    )


def save_itinerary(
    request: ItineraryRequest,
    itinerary: ItineraryData,
    client: Optional[Client] = None,
) -> SavedItinerary:
    """Persist a generated itinerary to the Supabase `itineraries` table."""
    supabase_client = client or get_supabase_client()

    record = {
        "destination": request.destination,
        "days": request.days,
        "budget": round(float(request.budget), 2),
        "travel_style": request.travel_style,
        "interests": request.interests,
        "budget_split": itinerary.budget_split.model_dump(),
        "day_wise_plan": [day.model_dump() for day in itinerary.day_wise_plan],
        "itinerary": itinerary.model_dump(),
    }

    try:
        response = supabase_client.table(ITINERARIES_TABLE).insert(record).execute()
    except Exception as exc:
        raise DatabaseError(f"Failed to save itinerary to Supabase: {exc}") from exc

    rows = response.data or []
    if not rows:
        raise DatabaseError("Supabase insert succeeded without returning a record.")

    return _row_to_saved_itinerary(rows[0])


def get_saved_trips(
    limit: int = 50,
    offset: int = 0,
    client: Optional[Client] = None,
) -> list[SavedItinerary]:
    """Fetch saved itineraries from Supabase ordered from newest to oldest."""
    supabase_client = client or get_supabase_client()

    try:
        response = (
            supabase_client.table(ITINERARIES_TABLE)
            .select("*")
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
    except Exception as exc:
        raise DatabaseError(f"Failed to fetch saved trips from Supabase: {exc}") from exc

    rows = response.data or []
    return [_row_to_saved_itinerary(row) for row in rows]
