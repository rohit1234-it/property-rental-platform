## AI Search (hybrid)

`POST /api/ai-search/` with a JWT token.

```json
{ "query": "2 bhk in Baner under 25000" }
```

How it works:
1. **Gemini** turns the sentence into filters (locality, BHK, rent).
2. **Pydantic** validates the output before it touches the database.
3. **Django Q objects** apply the hard rules exactly.
4. **Embeddings** rank the remaining properties by meaning (cosine similarity). Meaning-only queries use a minimum score, so unrelated questions return no results.
5. If the embedding service is down, the API falls back to filter-only results.

Setup: set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`, `GEMINI_EMBED_MODEL`) in `.env`, run `python manage.py migrate`, then `python manage.py embed_properties`.

Tests: `python -m pytest` (the LLM is mocked, so no API key is needed).
