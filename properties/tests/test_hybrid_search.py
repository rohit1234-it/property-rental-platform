from types import SimpleNamespace

import pytest

from properties.services import ai_search
from properties.services.ai_search import AISearchError, AISearchService
from properties.services.embeddings import EmbeddingError

NO_FILTERS = (
    '{"city": null, "locality": null, "unit_type": null, "min_rent": null, '
    '"max_rent": null, "furnished": null, "parking": null, "garden": null}'
)
BANER = (
    '{"city": null, "locality": "Baner", "unit_type": null, "min_rent": null, '
    '"max_rent": null, "furnished": null, "parking": null, "garden": null}'
)
FURNISHED_ONLY = (
    '{"city": null, "locality": null, "unit_type": null, "min_rent": null, '
    '"max_rent": null, "furnished": true, "parking": null, "garden": null}'
)


class FakeQS(list):
    """Stands in for a queryset: filter() returns itself, slicing works."""

    def filter(self, *args, **kwargs):
        return self


def prop(name, embedding):
    return SimpleNamespace(property_name=name, embedding=embedding)


def props():
    return FakeQS([prop("near", [1, 0]), prop("far", [0, 1]), prop("none", None)])


def raise_embedding_error(text):
    raise EmbeddingError("down")


def names(ranked):
    return [p.property_name for _, p in ranked]


def test_hard_filters_keep_weak_and_unscored_matches(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: BANER)
    monkeypatch.setattr(ai_search, "embed_query", lambda text: [1, 0])

    _, _, ranked, mode = AISearchService.hybrid_search(props(), "flat in Baner")

    assert mode == "filters+meaning"
    assert names(ranked) == ["near", "far", "none"]
    assert ranked[-1][0] is None


def test_no_filters_uses_meaning_with_min_score(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: NO_FILTERS)
    monkeypatch.setattr(ai_search, "embed_query", lambda text: [1, 0])

    _, _, ranked, mode = AISearchService.hybrid_search(props(), "quiet place for kids")

    assert mode == "meaning"
    assert names(ranked) == ["near"]


def test_embedding_down_with_filters_falls_back_to_filters_only(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: BANER)
    monkeypatch.setattr(ai_search, "embed_query", raise_embedding_error)

    _, _, ranked, mode = AISearchService.hybrid_search(props(), "flat in Baner")

    assert mode == "filters_only"
    assert names(ranked) == ["near", "far", "none"]


def test_embedding_down_without_filters_raises(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: NO_FILTERS)
    monkeypatch.setattr(ai_search, "embed_query", raise_embedding_error)

    with pytest.raises(AISearchError):
        AISearchService.hybrid_search(props(), "quiet place for kids")


def test_only_unsupported_filter_falls_back_to_meaning(monkeypatch):
    monkeypatch.setattr(ai_search, "_call_llm", lambda text: FURNISHED_ONLY)
    monkeypatch.setattr(ai_search, "embed_query", lambda text: [1, 0])

    _, ignored, _, mode = AISearchService.hybrid_search(props(), "furnished flat")

    assert mode == "meaning"
    assert ignored == ["furnished"]