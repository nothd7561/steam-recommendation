"""Tests for the candidate pool builder, on tiny made-up records."""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from gamefeel.collect import pool

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def game(appid, name="Game", positive=0, negative=0):
    """Small SteamSpy-style record."""
    return {"appid": appid, "name": name, "positive": positive, "negative": negative}


# --- passes ----------------------------------------------------------------

# appid 999999 is always rejected, even with plenty of reviews
def test_passes_rejects_999999():
    assert pool.passes(game(999999, positive=500), 0) is False


# an empty name fails
def test_passes_rejects_empty_name():
    assert pool.passes(game(1, name="", positive=500), 0) is False


# a missing name key fails
def test_passes_rejects_missing_name():
    assert pool.passes({"appid": 1, "positive": 500, "negative": 0}, 0) is False


# one review below the floor fails
def test_passes_below_floor_fails():
    assert pool.passes(game(1, positive=30, negative=19), 50) is False


# exactly at the floor passes
def test_passes_exactly_at_floor_passes():
    assert pool.passes(game(1, positive=30, negative=20), 50) is True


# missing positive/negative keys count as 0 reviews
def test_passes_missing_counts_are_zero():
    record = {"appid": 1, "name": "No counts"}
    assert pool.passes(record, 0) is True
    assert pool.passes(record, 1) is False


# --- merge_pages -----------------------------------------------------------

# a shared AppID keeps the later page's version, and appears once
def test_merge_pages_later_page_wins():
    page0 = {"1": game(1, name="Old"), "2": game(2)}
    page1 = {"1": game(1, name="New"), "3": game(3)}
    merged = pool.merge_pages([page0, page1])
    assert len(merged) == 3
    assert merged["1"]["name"] == "New"


# --- floor_report ----------------------------------------------------------

# 3, 60 and 900 reviews: all pass floor 0, two pass floor 50
def test_floor_report_counts_per_floor():
    records = {
        "1": game(1, positive=2, negative=1),
        "2": game(2, positive=50, negative=10),
        "3": game(3, positive=800, negative=100),
    }
    assert pool.floor_report(records, [0, 50]) == {0: 3, 50: 2}


# --- build_pool ------------------------------------------------------------

def write_pages(raw_dir):
    """Two page files. AppID 3 is in both; the later page gives it enough reviews."""
    page0 = {"1": game(1, positive=100), "2": game(2, positive=1), "3": game(3, positive=5)}
    page1 = {"3": game(3, positive=200), "4": game(4, positive=50)}
    (raw_dir / "0.json").write_text(json.dumps({"body": page0}))
    (raw_dir / "1.json").write_text(json.dumps({"body": page1}))


def real_pool_snapshot():
    """(size, modified time) of the real POOL_PATH file, or None if it doesn't exist."""
    if not pool.POOL_PATH.exists():
        return None
    stat = pool.POOL_PATH.stat()
    return (stat.st_size, stat.st_mtime)


# passing games plus seeds, sorted, no duplicates, and the same list is written to disk
def test_build_pool_sorted_with_seeds_and_no_duplicates(tmp_path):
    out_path = tmp_path / "pool.json"
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    write_pages(raw_dir)
    before = real_pool_snapshot()

    # floor 10: 1, 3 (later version) and 4 pass; 2 fails but is a seed; 5 is a seed only; 4 is both
    result = pool.build_pool(raw_dir, 10, [2, 4, 5], out_path=out_path)

    assert real_pool_snapshot() == before  # the real data/processed/pools.json was not touched
    assert result == [1, 2, 3, 4, 5]
    assert len(result) == len(set(result))
    assert json.loads(out_path.read_text()) == result


# a seed that fails the floor is still in the pool
def test_build_pool_adds_failing_seed(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    write_pages(raw_dir)
    before = real_pool_snapshot()

    result = pool.build_pool(raw_dir, 10, [2], out_path=tmp_path / "pool.json")

    assert real_pool_snapshot() == before  # the real data/processed/pools.json was not touched
    assert 2 in result  # game 2 has 1 review, below the floor of 10


# --- import safety ---------------------------------------------------------

# importing gamefeel.collect.pool must not open, create or connect to anything under data/
def test_import_does_not_touch_data_files():
    # fresh Python process with an audit hook; Python reports every open(),
    # mkdir and sqlite3.connect, so nothing is mocked
    code = textwrap.dedent("""
        import os, sys
        data_dir = os.path.normcase(os.path.abspath(sys.argv[1]))
        touched = []
        def under_data(p):
            return os.path.normcase(os.path.abspath(str(p))).startswith(data_dir)
        def hook(event, args):
            if event == "sqlite3.connect":
                touched.append("sqlite3.connect " + str(args[0]))
            elif event in ("open", "os.mkdir") and args and isinstance(args[0], (str, os.PathLike)):
                if under_data(args[0]):
                    touched.append(event + " " + str(args[0]))
        sys.addaudithook(hook)
        import gamefeel.collect.pool
        print(touched)
    """)
    result = subprocess.run(
        [sys.executable, "-c", code, str(PROJECT_ROOT / "data")],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]", "import touched: " + result.stdout.strip()
