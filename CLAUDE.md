# gamefeel

A Steam game recommender that matches games on "feel" rather than broad tags. Portfolio project.
- V1: tags and store descriptions. V2: review text embeddings. V3: CLIP embeddings of screenshots.
- Pipeline: A collect (`collect.py`), B cache raw JSON (`cache.py`) and SQLite tables (`db.py`),
  C clean (`clean.py`), D features (`features.py`), E similarity (`similarity.py`),
  F evaluate (`evaluate.py`), G Streamlit app (`app/streamlit_app.py`).

## How to work with me
- I write the pipeline code myself. Write code only when I explicitly ask for it; otherwise give step-by-step verbal guidance.
- Explain your reasoning, and use concrete numeric examples.
- Be direct and honest, not reassuring. Tell me when something is wrong or a bad idea.

## Conventions
- Plots use seaborn, not matplotlib directly.
- Raw API responses are cached as one JSON file per game per endpoint, with a `fetched_at` field. Never overwrite a cached file.
- Never commit data or secrets (`data/` contents and `.env` are gitignored).

## Polite API use
- Pace requests to stay under the limits below.
- Retry only on HTTP 429, 5xx, and timeouts, with backoff. Do not retry other errors.

## API limits: UNVERIFIED (estimates until I measure them)
- Store `appdetails`: ~200 requests / 5 min (UNVERIFIED)
- SteamSpy single-app calls: ~1 request / s (UNVERIFIED)
- SteamSpy `all` pages: 1 request / min (UNVERIFIED)
- `appreviews`: ~100 requests / 5 min (UNVERIFIED)

## Resume honesty rule
- Describe only what I actually built and measured.
- No "production", "deployed", or "large-scale" unless it is true.
- Never add or change numbers.
