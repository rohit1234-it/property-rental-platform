import hashlib
import math

DEFAULT_MIN_SCORE = 0.60  # tuned on Day 4 test data. Re-tune on real properties.


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cosine_similarity(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def rank_by_similarity(
    candidates, query_vector, min_score=DEFAULT_MIN_SCORE, limit=20, keep_unscored=False
):
    """Return [(score, property), ...], best first.

    Properties without a usable embedding have no score. They are dropped, unless
    keep_unscored=True, in which case they are appended at the end with score None.
    """
    scored = []
    unscored = []
    for prop in candidates:
        vector = prop.embedding
        if not vector or len(vector) != len(query_vector):
            unscored.append(prop)
            continue
        score = cosine_similarity(query_vector, vector)
        if score >= min_score:
            scored.append((score, prop))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if keep_unscored:
        scored.extend((None, prop) for prop in unscored)
    return scored[:limit]