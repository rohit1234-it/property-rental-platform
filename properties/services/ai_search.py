import logging
import os
import time
from typing import Literal, Optional
from properties.services.embeddings import EmbeddingError, embed_query
from properties.services.semantic_search import DEFAULT_MIN_SCORE, rank_by_similarity
from django.db.models import Q
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

# ---------------- EDIT 1: your Property model field names ----------------
# Use None if your model does not have that field.
FIELD_MAP = {
    "city": "city",
    "locality": "address",     # locality is searched inside the address text
    "unit_type": "bedrooms",
    "rent": "rent",
    "furnished": None,
    "parking": None,
    "garden": None,
}

# ---------------- EDIT 2: how unit type is STORED in your database -------
# Left side = what the AI returns. Right side = the value in your DB.
# Example if you store integers: {"1RK": 1, "1BHK": 1, "2BHK": 2, ...}
UNIT_TYPE_VALUES = {"1RK": 1, "1BHK": 1, "2BHK": 2, "3BHK": 3, "4BHK": 4}
# --------------------------------------------------------------------------


# Which FIELD_MAP key each AI filter depends on
FILTER_TO_FIELD_KEY = {
    "city": "city",
    "locality": "locality",
    "unit_type": "unit_type",
    "min_rent": "rent",
    "max_rent": "rent",
    "furnished": "furnished",
    "parking": "parking",
    "garden": "garden",
}



RETRYABLE_CODES = {429, 500, 503, 504}


class AISearchError(Exception):
    """Raised when AI search cannot produce usable filters."""

    def __init__(self, message, status_code=503):
        super().__init__(message)
        self.status_code = status_code


class PropertySearchFilters(BaseModel):
    city: Optional[str] = Field(default=None, description="City, only if stated")
    locality: Optional[str] = Field(default=None, description="Area, only if stated")
    unit_type: Optional[Literal["1RK", "1BHK", "2BHK", "3BHK", "4BHK"]] = None
    min_rent: Optional[int] = Field(default=None, ge=0)
    max_rent: Optional[int] = Field(default=None, ge=0)
    furnished: Optional[bool] = Field(default=None, description="True if furnished requested")
    parking: Optional[bool] = Field(default=None, description="True if parking requested")
    garden: Optional[bool] = Field(default=None, description="True if garden requested")

    def is_empty(self) -> bool:
        return not self.model_dump(exclude_none=True)


SYSTEM_PROMPT = """You extract property search filters from a user's sentence.
Rules:
- Return only data that matches the schema.
- If a value is not mentioned, use null. Never guess.
- Convert amounts to plain integers in rupees (15k = 15000, 12 thousand = 12000).
- If the sentence is not a property search, return all fields as null."""


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise AISearchError("AI search is not configured.", status_code=503)
    return genai.Client(api_key=api_key)


def _call_llm(user_text: str, max_attempts: int = 3) -> str:
    """Call the model. Retry only temporary errors. Returns the raw JSON string."""
    client = _get_client()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=user_text,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0,
                    response_mime_type="application/json",
                    response_schema=PropertySearchFilters,
                    max_output_tokens=300,
                ),
            )
            usage = response.usage_metadata
            logger.info(
                "AI search tokens: in=%s out=%s",
                usage.prompt_token_count,
                usage.candidates_token_count,
            )
            return response.text
        except errors.APIError as exc:
            if exc.code in RETRYABLE_CODES and attempt < max_attempts:
                logger.warning("Temporary LLM error %s, retry %s/%s", exc.code, attempt, max_attempts)
                time.sleep(2 * attempt)
                continue
            logger.error("LLM API error (not retrying): %s", exc)
            raise AISearchError("AI service is unavailable. Please try again.")
        except Exception as exc:
            logger.error("Unexpected LLM error: %s", exc)
            raise AISearchError("AI service is unavailable. Please try again.")

    raise AISearchError("AI service is unavailable. Please try again.")


def extract_filters(user_text: str, allow_empty: bool = False) -> PropertySearchFilters:
    """Sentence -> validated filters."""
    raw = _call_llm(user_text)
    try:
        filters = PropertySearchFilters.model_validate_json(raw)
    except ValidationError as exc:
        logger.error("Invalid LLM output: %s | raw=%s", exc, raw)
        raise AISearchError("Could not understand the search. Please rephrase.", status_code=422)

    if filters.is_empty() and not allow_empty:
        raise AISearchError(
            "Please describe the property you want, for example: 2 BHK in Baner under 25k.",
            status_code=400,
        )
    return filters


def build_q(filters: PropertySearchFilters) -> Q:
    """Validated filters -> Django Q object. Unmapped fields (None) are skipped."""
    f = FIELD_MAP
    q = Q()

    if filters.city and f["city"]:
        q &= Q(**{f"{f['city']}__icontains": filters.city})
    if filters.locality and f["locality"]:
        q &= Q(**{f"{f['locality']}__icontains": filters.locality})
    if filters.unit_type and f["unit_type"]:
        q &= Q(**{f["unit_type"]: UNIT_TYPE_VALUES[filters.unit_type]})
    if filters.min_rent is not None and f["rent"]:
        q &= Q(**{f"{f['rent']}__gte": filters.min_rent})
    if filters.max_rent is not None and f["rent"]:
        q &= Q(**{f"{f['rent']}__lte": filters.max_rent})
    if filters.furnished is not None and f["furnished"]:
        q &= Q(**{f["furnished"]: filters.furnished})
    if filters.parking is not None and f["parking"]:
        q &= Q(**{f["parking"]: filters.parking})
    if filters.garden is not None and f["garden"]:
        q &= Q(**{f["garden"]: filters.garden})
    return q


def unsupported_filters(filters: PropertySearchFilters) -> list:
    """Filters the user asked for that the Property model cannot filter on yet."""
    asked = filters.model_dump(exclude_none=True)
    return [
        name for name in asked
        if FIELD_MAP.get(FILTER_TO_FIELD_KEY[name]) is None
    ]


class AISearchService:
    @staticmethod
    def search(queryset, user_text: str):
        """Filters only (Day 3)."""
        filters = extract_filters(user_text)
        ignored = unsupported_filters(filters)
        asked = filters.model_dump(exclude_none=True)

        # Everything the user asked for is unsupported -> do not return all properties
        if len(ignored) == len(asked):
            raise AISearchError(
                f"Search by {', '.join(ignored)} is not supported yet.",
                status_code=400,
            )

        return filters, ignored, queryset.filter(build_q(filters))

    @staticmethod
    def hybrid_search(queryset, user_text: str, limit: int = 20):
        """Filters decide WHAT is allowed. Meaning decides the ORDER.

        Returns (filters, ignored_filters, ranked, mode). ranked is a list of
        (score, property); score is None when a property has no embedding yet.
        """
        filters = extract_filters(user_text, allow_empty=True)
        ignored = unsupported_filters(filters)
        asked = filters.model_dump(exclude_none=True)
        has_hard_filters = len(asked) > len(ignored)

        candidates = queryset.filter(build_q(filters))

        try:
            query_vector = embed_query(user_text)
        except EmbeddingError:
            if not has_hard_filters:
                raise AISearchError("Search is temporarily unavailable. Please try again.")
            # Meaning search is down, so fall back to the exact filters only
            fallback = [(None, prop) for prop in list(candidates[:limit])]
            return filters, ignored, fallback, "filters_only"

        ranked = rank_by_similarity(
            candidates,
            query_vector,
            min_score=-1.0 if has_hard_filters else DEFAULT_MIN_SCORE,
            limit=limit,
            keep_unscored=has_hard_filters,
        )
        mode = "filters+meaning" if has_hard_filters else "meaning"
        return filters, ignored, ranked, mode