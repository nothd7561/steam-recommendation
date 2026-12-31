"""Stage B: SQLite tables."""
import sqlite3
import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
#Every child table has a primary key so INSERT OR REPLACE has something to
#match on. Without a key, re-running the load would append duplicate rows.
#
#genre_id is TEXT and category_id is INTEGER on purpose: that is what Steam
#sends ("1" vs 2). Converting them is a cleaning step and belongs in Stage C.
SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS games (
        app_id                INTEGER PRIMARY KEY,
        name                  TEXT,
        type                  TEXT,
        is_free               INTEGER,   -- 0 or 1
        short_description     TEXT,
        about_the_game        TEXT,
        release_date_raw      TEXT,      -- e.g. "Aug 18, 2023", unparsed
        required_age          INTEGER,
        recommendations_total INTEGER,   -- NULL if missing
        metacritic_score      INTEGER,   -- NULL if missing
        price_initial_cents   INTEGER,   -- NULL if missing (e.g. free games)
        fetched_at            TEXT,      -- from the store wrapper
        ss_positive           INTEGER,   -- from SteamSpy, NULL if no SteamSpy file
        ss_negative           INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS game_genres (
        app_id      INTEGER,
        genre_id    TEXT,
        description TEXT,
        PRIMARY KEY (app_id, genre_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS game_categories (
        app_id      INTEGER,
        category_id INTEGER,
        description TEXT,
        PRIMARY KEY (app_id, category_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS game_tags (
        app_id INTEGER,
        tag    TEXT,      -- raw, trailing spaces kept
        votes  INTEGER,
        PRIMARY KEY (app_id, tag)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS game_screenshots (
        app_id   INTEGER,
        idx      INTEGER,  -- position in the store's screenshot list
        url_full TEXT,     -- raw, ?t= cache-buster kept
        PRIMARY KEY (app_id, idx)
    )
    """,
]

TABLES = ["games", "game_genres", "game_categories", "game_tags", "game_screenshots"]


def connect_to_db(db_path):
    """Connect to the SQLite database."""
    conn = sqlite3.connect(db_path)
    return conn


def create_tables(conn):
    """Create all tables if they do not exist yet."""
    for statement in SCHEMA:
        conn.execute(statement)


# ---------------------------------------------------------------------------
# Pure parse functions: dict in, rows out. No file or DB access here.
# ---------------------------------------------------------------------------
def as_dict(value):
    """Return value if it is a dict, else {}.

    Steam sometimes sends an empty object as [] instead of {}, and optional
    fields can be missing (None). This lets us call .get() safely either way.
    """
    return value if isinstance(value, dict) else {}


def as_list(value):
    """Return value if it is a list, else []."""
    return value if isinstance(value, list) else []


def parse_store(wrapper):
    """Turn one cached store appdetails file into table rows.

    wrapper looks like:
        {"fetched_at": ..., "url": ..., "status_code": ...,
         "body": {"1353230": {"success": true, "data": {...}}}}

    Returns None if the record should be skipped (no body, success false,
    or no "data" key). Otherwise returns a dict of row lists, one per table.
    """
    body = as_dict(wrapper.get("body"))
    if not body:
        return None

    # The body has one key: the AppID we asked for, as a string.
    app_id_str, entry = next(iter(body.items()))
    entry = as_dict(entry)
    if not entry.get("success") or "data" not in entry:
        return None

    data = as_dict(entry["data"])
    app_id = int(app_id_str)

    # Optional nested objects: missing or [] both become {} so .get() gives None.
    release_date = as_dict(data.get("release_date"))
    recommendations = as_dict(data.get("recommendations"))
    metacritic = as_dict(data.get("metacritic"))
    price = as_dict(data.get("price_overview"))

    # Column order matches the games table. The two SteamSpy columns are NULL
    # here; build_db fills them from the SteamSpy file.
    game_row = (
        app_id,
        data.get("name"),
        data.get("type"),
        1 if data.get("is_free") else 0,
        data.get("short_description"),
        data.get("about_the_game"),
        release_date.get("date"),
        data.get("required_age"),
        recommendations.get("total"),
        metacritic.get("score"),
        price.get("initial"),
        wrapper.get("fetched_at"),
        None,  # ss_positive
        None,  # ss_negative
    )

    genre_rows = [
        (app_id, g.get("id"), g.get("description"))
        for g in as_list(data.get("genres"))
    ]
    category_rows = [
        (app_id, c.get("id"), c.get("description"))
        for c in as_list(data.get("categories"))
    ]
    screenshot_rows = [
        (app_id, idx, s.get("path_full"))
        for idx, s in enumerate(as_list(data.get("screenshots")))
    ]

    return {
        "game": game_row,
        "genres": genre_rows,
        "categories": category_rows,
        "screenshots": screenshot_rows,
    }


def parse_steamspy(wrapper):
    """Turn one cached SteamSpy appdetails file into rows.

    Returns None if the record should be skipped (no body, name is null, or
    appid is missing). Otherwise returns:
        {"app_id": int, "positive": ..., "negative": ..., "tags": [rows]}
    Values are passed through raw; SteamSpy may send numbers as strings.
    """
    body = as_dict(wrapper.get("body"))
    if body.get("name") is None:
        return None

    # Without an appid we cannot link the record to a game, so skip it
    # instead of crashing with a KeyError.
    appid = body.get("appid")
    if appid is None:
        return None
    app_id = int(appid)

    # tags is a {name: votes} dict, or [] for untagged games. as_dict turns
    # [] into {}, so an untagged game produces zero rows.
    tags = as_dict(body.get("tags"))
    tag_rows = [(app_id, tag, votes) for tag, votes in tags.items()]

    return {
        "app_id": app_id,
        "positive": body.get("positive"),
        "negative": body.get("negative"),
        "tags": tag_rows,
    }


# ---------------------------------------------------------------------------
# DB writes
# ---------------------------------------------------------------------------
def write_store(conn, parsed):
    """Insert the rows from one parse_store() result.

    Each INSERT names its columns. The column list must match the order of
    values in the tuple from parse_store; naming them means adding or
    reordering a column in the table cannot silently shift values into the
    wrong column (a mismatch in count raises an error instead).
    """
    conn.execute(
        """
        INSERT OR REPLACE INTO games (
            app_id, name, type, is_free, short_description, about_the_game,
            release_date_raw, required_age, recommendations_total,
            metacritic_score, price_initial_cents, fetched_at,
            ss_positive, ss_negative
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        parsed["game"],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO game_genres (app_id, genre_id, description) VALUES (?, ?, ?)",
        parsed["genres"],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO game_categories (app_id, category_id, description) VALUES (?, ?, ?)",
        parsed["categories"],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO game_screenshots (app_id, idx, url_full) VALUES (?, ?, ?)",
        parsed["screenshots"],
    )


def write_steamspy(conn, parsed):
    """Insert the rows from one parse_steamspy() result.

    The counts go onto the existing games row. If there is no games row for
    this app_id (store file missing or skipped), the UPDATE matches nothing
    and the counts are dropped; the tags are still stored.
    """
    conn.execute(
        "UPDATE games SET ss_positive = ?, ss_negative = ? WHERE app_id = ?",
        (parsed["positive"], parsed["negative"], parsed["app_id"]),
    )
    conn.executemany(
        "INSERT OR REPLACE INTO game_tags (app_id, tag, votes) VALUES (?, ?, ?)",
        parsed["tags"],
    )


def load_json(path):
    """Read one JSON file."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_db(raw_dir, db_path, skipped=None):
    """Rebuild the database from the raw JSON cache.

    Reads raw_dir/games/*.json and raw_dir/steamspy/*.json and writes db_path.
    All tables are emptied first, so the DB always matches the raw files
    exactly and running this twice gives the same result.
    Returns {table_name: row_count}.

    skipped is optional. If you pass a dict, build_db fills it with the
    file names whose parse returned None:
        {"games": ["123.json", ...], "steamspy": [...]}
    Callers that do not pass it are unaffected.
    """
    if skipped is not None:
        skipped["games"] = []
        skipped["steamspy"] = []

    raw_dir = Path(raw_dir)
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = connect_to_db(db_path)
    try:
        # "with conn" wraps everything in one transaction: it commits if the
        # block finishes, and rolls back if anything raises.
        with conn:
            create_tables(conn)
            for table in TABLES:
                conn.execute(f"DELETE FROM {table}")  # table names are our own constants

            # Store first, so the games rows exist before SteamSpy updates them.
            for path in sorted((raw_dir / "games").glob("*.json")):
                parsed = parse_store(load_json(path))
                if parsed is not None:
                    write_store(conn, parsed)
                elif skipped is not None:
                    skipped["games"].append(path.name)

            for path in sorted((raw_dir / "steamspy").glob("*.json")):
                parsed = parse_steamspy(load_json(path))
                if parsed is not None:
                    write_steamspy(conn, parsed)
                elif skipped is not None:
                    skipped["steamspy"].append(path.name)

        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in TABLES
        }
    finally:
        conn.close()
    return counts


if __name__ == "__main__":
    # Same root as collect.py: src/gamefeel/store/db.py -> parents[3] is the project root.
    root = Path(__file__).resolve().parents[3]
    raw_dir = root / "data" / "raw"
    db_path = root / "data" / "processed" / "games.db"

    skipped = {}
    counts = build_db(raw_dir, db_path, skipped=skipped)

    print(f"Built {db_path}")
    print("Row counts:", counts)
    print("Skipped games/:", skipped["games"])
    print("Skipped steamspy/:", skipped["steamspy"])
