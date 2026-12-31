"""Tests for Stage B parse functions (and one small end-to-end build)."""
import json

from gamefeel.store.db import build_db, parse_steamspy, parse_store


def make_store_wrapper(app_id="100", data=None, success=True):
    """Build a small fake store wrapper shaped like data/raw/games/{id}.json."""
    entry = {"success": success}
    if data is not None:
        entry["data"] = data
    return {
        "fetched_at": "2026-12-20T00:00:00Z",
        "url": "https://example.invalid",
        "status_code": 200,
        "body": {app_id: entry},
    }


FULL_DATA = {
    "name": "Test Game",
    "type": "game",
    "is_free": False,
    "short_description": "Short.",
    "about_the_game": "<p>About</p>",
    "release_date": {"coming_soon": False, "date": "Aug 18, 2023"},
    "required_age": 0,
    "recommendations": {"total": 1234},
    "metacritic": {"score": 87, "url": "x"},
    "price_overview": {"initial": 1999, "final": 999},
    "genres": [{"id": "1", "description": "Action"}, {"id": "23", "description": "Indie"}],
    "categories": [{"id": 2, "description": "Single-player"}],
    "screenshots": [
        {"id": 0, "path_full": "https://a/1.jpg?t=5"},
        {"id": 1, "path_full": "https://a/2.jpg?t=5"},
    ],
}


# --- parse_store -----------------------------------------------------------
def test_store_full_record():
    rows = parse_store(make_store_wrapper("100", FULL_DATA))
    assert rows["game"] == (
        100, "Test Game", "game", 0, "Short.", "<p>About</p>", "Aug 18, 2023",
        0, 1234, 87, 1999, "2026-12-20T00:00:00Z", None, None,
    )
    # Raw values: genre ids stay strings, HTML and ?t= stay in.
    assert rows["genres"] == [(100, "1", "Action"), (100, "23", "Indie")]
    assert rows["categories"] == [(100, 2, "Single-player")]
    assert rows["screenshots"] == [(100, 0, "https://a/1.jpg?t=5"), (100, 1, "https://a/2.jpg?t=5")]


def test_store_success_false_is_skipped():
    assert parse_store(make_store_wrapper("100", data=None, success=False)) is None


def test_store_missing_data_key_is_skipped():
    assert parse_store(make_store_wrapper("100", data=None, success=True)) is None


def test_store_missing_body_is_skipped():
    assert parse_store({"fetched_at": "x", "body": None}) is None


def test_store_missing_optional_fields_become_null():
    data = {"name": "Bare", "type": "game", "is_free": True}
    rows = parse_store(make_store_wrapper("7", data))
    game = rows["game"]
    assert game[3] == 1          # is_free
    assert game[6] is None       # release_date_raw
    assert game[8] is None       # recommendations_total
    assert game[9] is None       # metacritic_score
    assert game[10] is None      # price_initial_cents
    assert rows["genres"] == [] and rows["categories"] == [] and rows["screenshots"] == []


def test_store_empty_list_instead_of_object():
    # Steam sometimes sends [] where an object is expected.
    data = dict(FULL_DATA, metacritic=[], price_overview=[], recommendations=[])
    game = parse_store(make_store_wrapper("100", data))["game"]
    assert game[8] is None and game[9] is None and game[10] is None


# --- parse_steamspy --------------------------------------------------------
def make_ss_wrapper(body):
    return {"fetched_at": "x", "url": "x", "status_code": 200, "body": body}


def test_steamspy_tags_kept_raw():
    body = {"appid": 100, "name": "Test", "positive": 10, "negative": 2,
            "tags": {"Action": 310, "Dystopian ": 5}}
    parsed = parse_steamspy(make_ss_wrapper(body))
    assert parsed["app_id"] == 100
    assert (parsed["positive"], parsed["negative"]) == (10, 2)
    # Trailing space in "Dystopian " is preserved.
    assert parsed["tags"] == [(100, "Action", 310), (100, "Dystopian ", 5)]


def test_steamspy_empty_list_tags_give_zero_rows():
    # Untagged but named: NOT skipped, just zero tag rows.
    body = {"appid": 100, "name": "Untagged", "positive": 0, "negative": 0, "tags": []}
    parsed = parse_steamspy(make_ss_wrapper(body))
    assert parsed is not None
    assert parsed["app_id"] == 100
    assert parsed["tags"] == []


def test_steamspy_null_name_is_skipped():
    body = {"appid": 100, "name": None, "tags": {}}
    assert parse_steamspy(make_ss_wrapper(body)) is None


def test_steamspy_missing_appid_is_skipped():
    # Has a name, but no "appid" key at all: skip instead of KeyError.
    body = {"name": "No Id", "positive": 1, "negative": 0, "tags": {"Action": 3}}
    assert parse_steamspy(make_ss_wrapper(body)) is None


# --- build_db (end to end on tmp files) -----------------------------------
def test_build_db_is_rebuildable(tmp_path):
    raw = tmp_path / "raw"
    (raw / "games").mkdir(parents=True)
    (raw / "steamspy").mkdir()
    (raw / "games" / "100.json").write_text(json.dumps(make_store_wrapper("100", FULL_DATA)))
    (raw / "games" / "200.json").write_text(json.dumps(make_store_wrapper("200", success=False)))
    (raw / "steamspy" / "100.json").write_text(json.dumps(make_ss_wrapper(
        {"appid": 100, "name": "Test", "positive": 10, "negative": 2, "tags": {"Action": 3}}
    )))
    db_path = tmp_path / "games.db"

    expected = {"games": 1, "game_genres": 2, "game_categories": 1,
                "game_tags": 1, "game_screenshots": 2}
    assert build_db(raw, db_path) == expected
    # Second run must give the same counts, not duplicates.
    assert build_db(raw, db_path) == expected


def test_build_db_reports_skipped_files(tmp_path):
    raw = tmp_path / "raw"
    (raw / "games").mkdir(parents=True)
    (raw / "steamspy").mkdir()
    (raw / "games" / "100.json").write_text(json.dumps(make_store_wrapper("100", FULL_DATA)))
    (raw / "games" / "200.json").write_text(json.dumps(make_store_wrapper("200", success=False)))
    (raw / "steamspy" / "300.json").write_text(json.dumps(make_ss_wrapper(
        {"appid": 300, "name": None, "tags": []}
    )))

    skipped = {}
    build_db(raw, tmp_path / "games.db", skipped=skipped)
    assert skipped == {"games": ["200.json"], "steamspy": ["300.json"]}
