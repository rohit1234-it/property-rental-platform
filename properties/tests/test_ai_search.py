import pytest
from pydantic import ValidationError

from properties.services import ai_search
from properties.services.ai_search import (
    AISearchError,
    PropertySearchFilters,
    build_q,
    extract_filters,
)


def test_rejects_negative_rent():
    with pytest.raises(ValidationError):
        PropertySearchFilters(max_rent=-5)


def test_rejects_unknown_unit_type():
    with pytest.raises(ValidationError):
        PropertySearchFilters(unit_type="10BHK")


def test_extract_filters_parses_llm_json(monkeypatch):
    fake = (
        '{"city": null, "locality": "Baner", "unit_type": "2BHK", '
        '"min_rent": null, "max_rent": 25000, "furnished": true, '
        '"parking": null, "garden": null}'
    )
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: fake)

    filters = extract_filters("2 bhk furnished in Baner under 25k")

    assert filters.locality == "Baner"
    assert filters.max_rent == 25000
    assert filters.furnished is True


def test_extract_filters_bad_json(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: "not json at all")
    with pytest.raises(AISearchError):
        extract_filters("anything")


def test_extract_filters_all_null_is_rejected(monkeypatch):
    all_null = (
        '{"city": null, "locality": null, "unit_type": null, "min_rent": null, '
        '"max_rent": null, "furnished": null, "parking": null, "garden": null}'
    )
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: all_null)

    with pytest.raises(AISearchError) as exc:
        extract_filters("tell me a joke")
    assert exc.value.status_code == 400


def test_build_q_empty_and_filled():
    assert not build_q(PropertySearchFilters())
    assert build_q(PropertySearchFilters(locality="Baner"))