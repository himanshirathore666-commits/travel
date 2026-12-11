"""Pydantic schemas for travel itinerary request validation and structured responses."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ItineraryRequest(BaseModel):
    """Request payload for generating a personalized travel itinerary."""

    destination: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Target destination (city, region, or country).",
        examples=["Kyoto, Japan"],
    )
    days: int = Field(
        ...,
        ge=1,
        le=30,
        description="Number of days for the trip (1 to 30).",
        examples=[5],
    )
    budget: float = Field(
        ...,
        gt=0,
        description="Total trip budget in USD.",
        examples=[2000.0],
    )
    travel_style: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Preferred travel style (e.g., budget, mid-range, luxury, adventure, relaxed, family).",
        examples=["mid-range"],
    )
    interests: list[str] = Field(
        ...,
        min_length=1,
        description="Traveler interests (e.g., food, culture, temples, nature).",
        examples=[["culture", "local food", "temples"]],
    )

    @field_validator("destination", "travel_style", mode="before")
    @classmethod
    def strip_required_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be blank or whitespace only.")
            return cleaned
        return value

    @field_validator("interests", mode="before")
    @classmethod
    def normalize_interests(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw_items = value.split(",")
        elif isinstance(value, list):
            raw_items = value
        else:
            raise ValueError("Interests must be a list of strings.")

        cleaned: list[str] = []
        seen: set[str] = set()
        for item in raw_items:
            if not isinstance(item, str):
                raise ValueError("Each interest must be a string.")
            text = item.strip()
            if text and text.lower() not in seen:
                seen.add(text.lower())
                cleaned.append(text)

        if not cleaned:
            raise ValueError("At least one non-empty interest is required.")
        return cleaned


class BudgetSplit(BaseModel):
    """Structured breakdown of the total trip budget across key categories."""

    accommodation: float = Field(..., ge=0, description="Estimated lodging cost.")
    food: float = Field(..., ge=0, description="Estimated meals and dining cost.")
    activities: float = Field(..., ge=0, description="Estimated attractions, tours, and tickets cost.")
    transport: float = Field(..., ge=0, description="Estimated local transit and transfers cost.")
    miscellaneous: float = Field(..., ge=0, description="Buffer for shopping, tips, and incidentals.")
    total: Optional[float] = Field(default=None, ge=0, description="Sum of all budget categories.")
    currency: str = Field(default="USD", min_length=3, max_length=10)

    @model_validator(mode="after")
    def populate_total(self) -> "BudgetSplit":
        computed = round(
            self.accommodation
            + self.food
            + self.activities
            + self.transport
            + self.miscellaneous,
            2,
        )
        if self.total is None:
            self.total = computed
        return self


class ActivityItem(BaseModel):
    """Single scheduled activity within a day's plan."""

    time_of_day: str = Field(
        ...,
        min_length=1,
        description="Time slot such as Morning, Afternoon, or Evening.",
    )
    title: str = Field(..., min_length=1, description="Short title of the activity.")
    description: str = Field(..., min_length=1, description="Details on what to do and see.")
    location: Optional[str] = Field(default=None, description="Neighborhood, venue, or landmark.")
    estimated_cost: float = Field(default=0.0, ge=0, description="Estimated cost in USD.")


class MealRecommendations(BaseModel):
    """Suggested dining options or dishes for a given day."""

    breakfast: Optional[str] = None
    lunch: Optional[str] = None
    dinner: Optional[str] = None


class DayPlan(BaseModel):
    """Complete itinerary plan for a single day of the trip."""

    day: int = Field(..., ge=1, description="1-based day index.")
    title: str = Field(..., min_length=1, description="Theme or headline for the day.")
    summary: str = Field(..., min_length=1, description="Brief overview of the day's flow.")
    activities: list[ActivityItem] = Field(..., min_length=1)
    meals: Optional[MealRecommendations] = None
    accommodation_tip: Optional[str] = Field(
        default=None,
        description="Suggested area or style of stay for this part of the trip.",
    )
    estimated_daily_cost: float = Field(..., ge=0, description="Estimated total spend for the day.")


class ItineraryData(BaseModel):
    """Full structured itinerary generated by the AI service."""

    destination: str
    days: int = Field(..., ge=1)
    total_budget: float = Field(..., gt=0)
    currency: str = Field(default="USD")
    travel_style: str
    interests: list[str]
    overview: str = Field(..., min_length=1, description="High-level summary of the trip.")
    budget_split: BudgetSplit
    day_wise_plan: list[DayPlan] = Field(..., min_length=1)
    local_tips: list[str] = Field(default_factory=list)
    packing_tips: list[str] = Field(default_factory=list)


class SavedItinerary(BaseModel):
    """Persisted itinerary record returned by /generate-itinerary and /saved-trips."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    created_at: Optional[datetime] = None
    destination: str
    days: int
    budget: float
    travel_style: str
    interests: list[str]
    budget_split: BudgetSplit
    day_wise_plan: list[DayPlan]
    itinerary: ItineraryData


class SavedTripsResponse(BaseModel):
    """Response envelope for listing saved itineraries."""

    trips: list[SavedItinerary]
    count: int
