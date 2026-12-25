import logging
import os
import time

from google import genai
from google.genai import errors, types

logger = logging.getLogger(__name__)

EMBED_DIM = 768  # must match the size of the stored vectors
RETRYABLE_CODES = {429, 500, 503, 504}


class EmbeddingError(Exception):
    """Raised when text could not be embedded."""


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EmbeddingError("Embeddings are not configured.")
    return genai.Client(api_key=api_key)


def _embed(texts, task_type, max_attempts=3):
    client = _get_client()
    model = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")

    for attempt in range(1, max_attempts + 1):
        try:
            result = client.models.embed_content(
                model=model,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=EMBED_DIM,
                ),
            )
            return [list(e.values) for e in result.embeddings]
        except errors.APIError as exc:
            if exc.code in RETRYABLE_CODES and attempt < max_attempts:
                logger.warning(
                    "Temporary embedding error %s, retry %s/%s", exc.code, attempt, max_attempts
                )
                time.sleep(2 * attempt)
                continue
            logger.error("Embedding API error (not retrying): %s", exc)
            raise EmbeddingError("Embedding service is unavailable.")
        except Exception as exc:
            logger.error("Unexpected embedding error: %s", exc)
            raise EmbeddingError("Embedding service is unavailable.")

    raise EmbeddingError("Embedding service is unavailable.")


def embed_documents(texts):
    """Embed property texts (used when saving properties)."""
    return _embed(texts, "RETRIEVAL_DOCUMENT")


def embed_query(text):
    """Embed a user's search sentence (used at search time)."""
    return _embed([text], "RETRIEVAL_QUERY")[0]


def property_to_text(prop) -> str:
    """Meaning-carrying text for one property.

    No rent or deposit (the Day 3 filters handle numbers exactly), and no owner or
    other private data.
    """
    parts = [
        prop.property_name,
        f"{prop.bedrooms} bedroom {prop.property_type} with {prop.bathrooms} bathroom(s)",
        f"Located at {prop.address}, {prop.city}, {prop.state}.",
        prop.description,
    ]
    return " ".join(str(p).strip() for p in parts if p)