from types import SimpleNamespace

from properties.services.semantic_search import (
    cosine_similarity,
    rank_by_similarity,
    text_hash,
)


def prop(name, embedding):
    return SimpleNamespace(property_name=name, embedding=embedding)


def test_cosine_identical_and_orthogonal():
    assert round(cosine_similarity([1, 0], [1, 0]), 6) == 1.0
    assert round(cosine_similarity([1, 0], [0, 1]), 6) == 0.0


def test_cosine_zero_vector_is_safe():
    assert cosine_similarity([0, 0], [1, 1]) == 0.0


def test_rank_orders_best_first():
    query = [1, 0]
    ranked = rank_by_similarity(
        [prop("far", [0.2, 1]), prop("near", [1, 0.1])], query, min_score=0.0
    )
    assert [p.property_name for _, p in ranked] == ["near", "far"]


def test_rank_drops_below_min_score():
    ranked = rank_by_similarity([prop("far", [0, 1])], [1, 0], min_score=0.6)
    assert ranked == []


def test_rank_skips_missing_or_wrong_size_embeddings():
    candidates = [prop("none", None), prop("short", [1]), prop("ok", [1, 0])]
    ranked = rank_by_similarity(candidates, [1, 0], min_score=0.0)
    assert [p.property_name for _, p in ranked] == ["ok"]


def test_rank_respects_limit():
    candidates = [prop(str(i), [1, 0]) for i in range(5)]
    assert len(rank_by_similarity(candidates, [1, 0], min_score=0.0, limit=2)) == 2


def test_text_hash_changes_with_text():
    assert text_hash("a") == text_hash("a")
    assert text_hash("a") != text_hash("b")