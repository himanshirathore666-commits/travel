"""Groq AI service for generating structured travel itineraries."""

import json
import os
import re
from typing import Optional

from groq import Groq
from pydantic import ValidationError

try:
    from .schemas import ItineraryData, ItineraryRequest
except ImportError:
    from schemas import ItineraryData, ItineraryRequest

GROQ_MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """You are an expert travel planner and budgeting assistant.
Generate realistic, well-paced, structured travel itineraries tailored to the user's destination, trip duration, total budget, travel style, and interests.

You MUST respond with a single valid JSON object (no markdown, no commentary) matching this exact schema:
{
  "destination": "string",
  "days": integer,
  "total_budget": number,
  "currency": "USD",
  "travel_style": "string",
  "interests": ["string"],
  "overview": "string (2-3 sentences summarizing the trip)",
  "budget_split": {
    "accommodation": number,
    "food": number,
    "activities": number,
    "transport": number,
    "miscellaneous": number,
    "total": number,
    "currency": "USD"
  },
  "day_wise_plan": [
    {
      "day": integer (starting at 1 through total days),
      "title": "string",
      "summary": "string",
      "activities": [
        {
          "time_of_day": "Morning | Afternoon | Evening | Night",
          "title": "string",
          "description": "string",
          "location": "string",
          "estimated_cost": number
        }
      ],
      "meals": {
        "breakfast": "string",
        "lunch": "string",
        "dinner": "string"
      },
      "accommodation_tip": "string",
      "estimated_daily_cost": number
    }
  ],
  "local_tips": ["string"],
  "packing_tips": ["string"]
}

Rules:
1. Create exactly the requested number of days in `day_wise_plan`, numbered sequentially starting at 1.
2. Ensure `budget_split` categories are non-negative numbers whose sum equals `total_budget` (within rounding).
3. Tailor lodging, dining, and activity costs to the requested `travel_style` and `total_budget`.
4. Include 3 to 4 concrete, geographically coherent activities per day aligned with the traveler's `interests`.
5. Keep all monetary values numeric (no currency symbols inside numbers) in USD."""


class AIServiceError(Exception):
    """Raised when the AI itinerary generation or response parsing fails."""


class AIConfigurationError(AIServiceError):
    """Raised when required Groq configuration is missing."""


def get_groq_client() -> Groq:
    """Create a Groq client using the GROQ_API_KEY environment variable."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise AIConfigurationError("GROQ_API_KEY environment variable is not set.")
    return Groq(api_key=api_key)


def _extract_json_payload(raw_content: str) -> dict:
    """Parse JSON content from the LLM response, stripping optional code fences."""
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _build_user_prompt(request: ItineraryRequest) -> str:
    """Format the validated itinerary request into a clear prompt for Groq."""
    interests_str = ", ".join(request.interests)
    return (
        f"Plan a {request.days}-day trip to {request.destination}.\n"
        f"Total budget: ${request.budget:.2f} USD\n"
        f"Travel style: {request.travel_style}\n"
        f"Interests: {interests_str}\n\n"
        "Return only the structured JSON itinerary."
    )


def generate_itinerary(
    request: ItineraryRequest,
    client: Optional[Groq] = None,
) -> ItineraryData:
    """Call Groq llama-3.3-70b-versatile and return a validated ItineraryData object."""
    groq_client = client or get_groq_client()

    try:
        completion = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(request)},
            ],
            temperature=0.4,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        raise AIServiceError(f"Groq API request failed: {exc}") from exc

    raw_content = (
        completion.choices[0].message.content
        if completion.choices and completion.choices[0].message
        else None
    )
    if not raw_content:
        raise AIServiceError("Groq API returned an empty response.")

    try:
        payload = _extract_json_payload(raw_content)
    except json.JSONDecodeError as exc:
        raise AIServiceError(f"Groq API returned invalid JSON: {exc}") from exc

    # Ensure core request attributes are consistently populated even if omitted by the model.
    payload.setdefault("destination", request.destination)
    payload.setdefault("days", request.days)
    payload.setdefault("total_budget", request.budget)
    payload.setdefault("travel_style", request.travel_style)
    payload.setdefault("interests", request.interests)

    try:
        return ItineraryData.model_validate(payload)
    except ValidationError as exc:
        raise AIServiceError(
            f"Generated itinerary failed schema validation: {exc}"
        ) from exc
