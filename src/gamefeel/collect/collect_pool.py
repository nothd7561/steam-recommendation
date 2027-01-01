"""Stage A: fetch store and SteamSpy details for every game in the pool."""
from gamefeel.collect.pool import POOL_PATH
from gamefeel.collect.collect import fetch_one
from pathlib import Path
import json
import sys, time
from collections import Counter

file_dir = Path(__file__).resolve().parents[3]

STORE_DIR = file_dir / 'data' / 'raw' / 'games'
SPY_DIR = file_dir / 'data' / 'raw' / 'steamspy'

def load_pool(pool_path):
    with open(pool_path, "r") as file:
        pool_ids = json.load(file)

    return pool_ids

def collect_source(pool_ids, raw_dir, make_url, is_available, pause, limit=None):
    counts = Counter()

    start_time = time.perf_counter()

    for i, game_id in enumerate(pool_ids, start=1):
        url = make_url(game_id)
        if limit is not None and i > limit:
            break
        label, record = fetch_one(
            game_id,
            raw_dir,
            url,
            is_available,
            pause)

        counts[label] += 1
        if i % 25 == 0: 
            print(f"{i}, counts so far is {sum(counts.values())}")

    done = sum(counts.values())
    elapsed = time.perf_counter() - start_time
    if done > 0:
        print(elapsed / done )

    return counts

if __name__ == "__main__":
    source = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None

    pool_ids = load_pool(POOL_PATH)

    if source == "store":
        make_url = lambda game_id: f"https://store.steampowered.com/api/appdetails?appids={game_id}&cc=us&l=english"
        check = lambda body, game_id: body.get(str(game_id), {}).get("success") is True
        raw_dir, pause = STORE_DIR, 2
    elif source == "steamspy":
        make_url = lambda game_id: f"https://steamspy.com/api.php?request=appdetails&appid={game_id}"
        check = lambda body, game_id: bool(body.get("name"))
        raw_dir, pause = SPY_DIR, 1.1
    else:
        raise ValueError(f"Unknown source: {source}. Use 'store' or 'steamspy'.")

    counts = collect_source(pool_ids, raw_dir, make_url, check, pause, limit)
    print(f"{source}: {dict(counts)}")