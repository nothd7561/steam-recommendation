# gamefeel

A Steam game recommender that matches games on "feel" rather than broad tags. Portfolio project.
- V1: tags and store descriptions. V2: review text embeddings. V3: CLIP embeddings of screenshots.
- Pipeline, under `src/gamefeel/`:
  - A collect (`collect/`): `collect.py` (fetch + raw JSON cache, `fetch_one`), `pool.py` (pool of ids from SteamSpy `all` pages), `collect_pool.py` (store + SteamSpy details for the pool).
  - B/C store (`store/`): `db.py` (raw JSON -> SQLite tables), `clean.py` (games_clean, tags_clean).
  - D/E model (`model/`): `features.py` (text, tags, attrs blocks), `similarity.py` (per-block cosine, combine, top_k).
  - F evaluation (`evaluation/`): `seeds.py`, `methods.py`, `make_sheet.py`, `evaluate.py`, `failures.py`. Eval files live in `eval/`; rubric in `rubric.md`.
  - G Streamlit app (`app/streamlit_app.py`, stub).

## Commands (run from the project root with the venv active)
- `pytest`
- `python -m gamefeel.collect.collect`: SteamSpy `all` pages (network).
- `python -m gamefeel.collect.pool`: writes `data/processed/pools.json`.
- `python -m gamefeel.collect.collect_pool store|steamspy [limit]`: details for the pool (network).
- `python -m gamefeel.store.db`, then `python -m gamefeel.store.clean`: rebuild `data/processed/games.db`.
- `python -m gamefeel.model.features`: writes `data/processed/features/`.
- `python -m gamefeel.model.similarity`: prints top 10 for the hand-picked seeds.
- `python -m gamefeel.evaluation.seeds`: OVERWRITES `eval/seeds.json`; do not rerun.
- `python -m gamefeel.evaluation.methods`: writes `eval/recommendations.json`.
- `python -m gamefeel.evaluation.make_sheet`: appends ungraded pairs to `eval/judgments.csv`.
- `python -m gamefeel.evaluation.evaluate dev`: report + `eval/hit_rate_dev.png`. `evaluate test --final` is run once, at the end.
- `python -m gamefeel.evaluation.failures`: why V1 missed dev seeds.

## How to work with me
- I write the pipeline code myself. Write code only when I explicitly ask for it; otherwise give step-by-step verbal guidance.
- Explain your reasoning, and use concrete numeric examples.
- Be direct and honest, not reassuring. Tell me when something is wrong or a bad idea.
- Do not modify files under src/ or tests/ unless I explicitly ask. If I paste code, review it in words; do not rewrite it.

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

## Observed data findings (2026-12-17)
Observed on these 8 games only; do not generalize: Bomb Rush Cyberfunk (BRC) 1353230, Hi-Fi Rush 1817230, Going Under 1154810, Tactical Breach Wizards (TBW) 1043810, ODDCORE 2896260, Lucid Blocks 3495730, Elementallis 1304280, Astronomics 1975520. Store details inspected for the first six only. Release years for Elementallis (2026) and Astronomics (2025) come from me, not from the data.

**Store appdetails** (`cc=us&l=english`)
- Keyed by AppID string: check `success`, then `data`. `type` was "game" for all six.
- Types are inconsistent: genres ids are strings, categories ids are ints. Empty objects sometimes come back as `[]` (mac/linux_requirements for BRC and TBW).
- Genres per game range 1-4 (Hi-Fi Rush: Action only; TBW: no Action; ODDCORE includes "Early Access"). Categories are mostly noise with duplicate descriptions (DualShock, DualSense); only Single-player is informative.
- Text: `about_the_game` equals `detailed_description` for BRC, Lucid Blocks, Going Under; detailed_description adds edition marketing for Hi-Fi Rush (Deluxe), TBW (Special Edition), ODDCORE (Discord header). Both contain HTML with media tags/URLs to strip.
- `short_description` is clean text but describes an update, not the game, for Hi-Fi Rush: use the first paragraph of about_the_game there. TBW's text names games it says it is NOT (roguelike, XCOM, Into the Breach); bag-of-words cannot read negation. `supported_languages` contains HTML for several games.
- Optional fields vary: `metacritic` only on Hi-Fi Rush (90) and TBW (87); `dlc` missing on ODDCORE; `demos` only on TBW; `controller_support` missing on Lucid Blocks; a press `reviews` quote field on ODDCORE, Going Under, TBW. `recommendations.total` and `price_overview` present on all six.
- `mac_requirements` can be filled while `platforms.mac` is false (Going Under): use `platforms`.
- Screenshots per game: BRC 15, Hi-Fi Rush 5, Going Under 18, TBW 11, ODDCORE 43, Lucid Blocks 11 (total 103; ODDCORE = 42%). Each has a 600x338 thumbnail and 1920x1080 full URL, with a `?t=` cache-buster to strip.
- `dlc` and `demos` list other AppIDs; index only `type == "game"`.
- Price/discount is a snapshot and disagrees between store and SteamSpy: not a feature.

**SteamSpy**
- `tags` is a name->votes dict capped at exactly 20 (6 of 6 tagged games). Untagged games return `tags` as `[]` (empty list): treat `[]` as `{}` everywhere.
- Blank (empty tags AND 0 positive / 0 negative): ODDCORE (Jan 2026), Lucid Blocks (Mar 2026); 2 of 8 games checked. NOT explained by release date: Elementallis (2026) and Astronomics (2025) have full data. Cause unknown. Report blank rate at scale.
- Numeric quirks: `score_rank` "" for some; `price`/`discount` are strings; `owners` is a range string. `userscore` = floor(pos/(pos+neg)*100) on 5 games, but 0 for Astronomics despite 377/40: compute our own rate from the counts, never use userscore.
- Tag cleaning: near-duplicates (Cartoon vs Cartoony; Rogue-lite / Rogue-like / Action Roguelike; several Turn-Based variants), trailing whitespace ("Dystopian "). Vote scale differs by game (top tag 310 for Going Under, 124 for Elementallis), so votes need per-game normalization. Example: BRC and Hi-Fi Rush share 8 exact tags of 20 each -> overlap 8/32 = 0.25; merging Cartoon/Cartoony gives 9/31 = 0.29.
- Tag content: Hi-Fi Rush and Going Under have "Beat 'em up" (84, 298); BRC does not. Action, Colorful, Cyberpunk appear in BRC, Hi-Fi Rush, and Going Under. TBW has no visual-style tags. One of my four core seeds (ODDCORE) has no tags.

**Review count reconciliation** (SteamSpy pos+neg vs store `recommendations.total`): BRC 12,751 vs 12,752; Hi-Fi Rush 27,727 vs 27,730; Going Under 2,739 vs 2,742; TBW 11,756 vs 11,759; Lucid Blocks 0 vs 5,598; ODDCORE 0 vs 1,223. For BRC, store page English = 12,639 and all languages = 15,908, so SteamSpy matches recommendations.total, NOT English-only and NOT all-language. Never call SteamSpy counts "English" or "all reviews". The 3,156-review gap to 15,908 is unexplained.

**DECIDED (by me):** untagged games fall back to genres, categories, and description.

**UNDER CONSIDERATION (not decided; list, do not resolve)**
- Evaluation: relevance labels need human judgment (any automatic key is circular with tags). Possible plan: 6 hand-picked seeds + ~24 random seeds; written rubric first; pooled top-10 from all systems judged blind to system; split dev/test by seed; single rater (state as a limitation). With 6 seeds, hit rate@10 moves in steps of 16.7 pts.
- Cache layer (not yet confirmed): one file per game per source; wrapper with fetched_at, url, status, untouched body; cache-first; cache success:false responses; retry only 429/5xx/timeouts with 2/4/8/16/32 s backoff, respect Retry-After; always set a timeout; pace per source; descriptive User-Agent.

**OPEN:** rating source and tolerance when SteamSpy disagrees with recommendations.total (an absolute floor plus a relative tolerance); per-game tag vote normalization; tag synonym merging policy; screenshot cap per game for V3; popularity baseline source (store recommendations.total is the only field present on all six).

**UNVERIFIED:** all API rate limits; terms of use for collecting at scale; the appreviews endpoint (my requests returned the Steam front page; cause unknown); bulk source of AppIDs; cause of SteamSpy blanks.

## Current state in code (2027-01-01; read from the code and eval/ files, not decisions)
Where the items above are already implemented one way. Listed, not resolved.
- Evaluation: `eval/seeds.json` has dev 10 (the 6 hand-picked + 4 random), test 20, rejected 6. Grades 0/1/2 in `eval/judgments.csv` (`x` = 0, blank = ungraded; anything else raises). Methods in `recommendations.json`: v1_combined, text_only, tags_only, attrs_only, popularity, random, v1_tags_heavy, v1_no_attrs. The test report uses only v1_combined, tags_only, popularity.
- Cache layer: `fetch_one` is cache-first and writes the wrapper (fetched_at, url, status_code, body), including success:false bodies. Differs from the plan: `get_with_retry` retries any request error (4xx too), 5 tries with 2/4/8/16 s backoff, no Retry-After, no User-Agent. Pauses: store 2 s, SteamSpy 1.1 s, `all` pages 60 s.
- Rating source: `n_reviews` and `rate` come from SteamSpy positive + negative; no check against recommendations.total.
- Tag votes: features default to `tag_mode="binary"` then TF-IDF, so votes are not used by default.
- Tag synonyms: `cartoony` -> `cartoon`, `comedy` -> `funny`.
- Popularity baseline: SteamSpy `n_reviews`, not recommendations.total.
- Screenshots: stored in `game_screenshots`, not used by any feature yet.
