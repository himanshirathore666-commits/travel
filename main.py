"""FastAPI application exposing travel itinerary generation and retrieval endpoints."""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

try:
    from .ai_service import AIConfigurationError, AIServiceError, generate_itinerary
    from .database import (
        DatabaseConfigurationError,
        DatabaseError,
        get_saved_trips,
        save_itinerary,
    )
    from .schemas import ItineraryRequest, SavedItinerary, SavedTripsResponse
except ImportError:
    from ai_service import AIConfigurationError, AIServiceError, generate_itinerary
    from database import (
        DatabaseConfigurationError,
        DatabaseError,
        get_saved_trips,
        save_itinerary,
    )
    from schemas import ItineraryRequest, SavedItinerary, SavedTripsResponse

# Load environment variables from backend/.env if present, then fall back to CWD .env.
_BACKEND_ENV = Path(__file__).resolve().parent / ".env"
if _BACKEND_ENV.exists():
    load_dotenv(dotenv_path=_BACKEND_ENV)
else:
    load_dotenv()


def _parse_cors_origins() -> list[str]:
    raw_origins = os.getenv("CORS_ORIGINS", "").strip()
    if not raw_origins:
        return ["*"]
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


cors_origins = _parse_cors_origins()

app = FastAPI(
    title="AI Travel Itinerary Planner API",
    description="Generates structured travel itineraries using Groq and stores them in Supabase.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.post(
    "/generate-itinerary",
    response_model=SavedItinerary,
    status_code=status.HTTP_200_OK,
    tags=["Itineraries"],
)
def create_itinerary(request: ItineraryRequest) -> SavedItinerary:
    """Generate a structured itinerary via Groq and persist it to Supabase."""
    try:
        itinerary = generate_itinerary(request)
        return save_itinerary(request, itinerary)
    except (AIConfigurationError, DatabaseConfigurationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except AIServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@app.get(
    "/saved-trips",
    response_model=SavedTripsResponse,
    status_code=status.HTTP_200_OK,
    tags=["Itineraries"],
)
def list_saved_trips(
    limit: int = Query(default=50, ge=1, le=100, description="Max number of trips to return."),
    offset: int = Query(default=0, ge=0, description="Pagination offset."),
) -> SavedTripsResponse:
    """Retrieve saved itineraries from the Supabase `itineraries` table."""
    try:
        trips = get_saved_trips(limit=limit, offset=offset)
        return SavedTripsResponse(trips=trips, count=len(trips))
    except DatabaseConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
