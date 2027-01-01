"""Stage F5: build the blind judging sheet. One row per (seed, game) pair to grade."""
import csv
import json
import random

from gamefeel.model.features import db_path, file_dir
from gamefeel.store.clean import load_clean_games

SEEDS_PATH = file_dir / "eval" / "seeds.json"
RECS_PATH = file_dir / "eval" / "recommendations.json"
SHEET_PATH = file_dir / "eval" / "judgments.csv"   
COLUMNS = ["seed_id", "seed_name", "game_id", "game_name", "url", "grade"]


def load_existing_pairs(path):
    """Set of (seed_id, game_id) pairs already in the sheet, graded or not."""
    pairs = set()
    if not path.exists():
        return pairs
    with open(path, "r", newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            pairs.add((int(row["seed_id"]), int(row["game_id"])))
    return pairs


def games_for_seed(recs, seed_id, methods):
    games = set()
    for method_name in methods:
        for game_id in recs[method_name][str(seed_id)]:
            games.add(game_id)
    return games


def build_rows(recs, seed_ids, names, existing, methods, rng_seed=42):
    """New rows to grade. No method column, and the order inside each seed is shuffled."""
    rng = random.Random(rng_seed)
    rows = []
    for seed_id in seed_ids:
        game_ids = sorted(games_for_seed(recs, seed_id, methods))
        rng.shuffle(game_ids)
        for game_id in game_ids:
            if (seed_id, game_id) in existing:
                continue
            rows.append({
                "seed_id": seed_id,
                "seed_name": names.loc[seed_id],
                "game_id": game_id,
                "game_name": names.loc[game_id],
                "url": "https://store.steampowered.com/app/" + str(game_id),
                "grade": "",
            })
    return rows


def write_rows(rows, path):
    """Create the file with a header on the first run, otherwise append the new rows."""
    is_new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    if is_new:
        mode = "w"
        encoding = "utf-8-sig"
    else:
        mode = "a"
        encoding = "utf-8"
    with open(path, mode, newline="", encoding=encoding) as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if is_new:
            writer.writeheader()
        for row in rows:
            writer.writerow(row)


if __name__ == "__main__":
    with open(SEEDS_PATH, "r") as file:
        seeds = json.load(file)
    with open(RECS_PATH, "r") as file:
        recs = json.load(file)

    names = load_clean_games(db_path)["name"]
    

    existing = load_existing_pairs(SHEET_PATH)
    
    seed_ids = seeds["test"]
    methods = ["v1_combined", "tags_only", "popularity"]
    rows = build_rows(recs, seed_ids, names, existing, methods)
    write_rows(rows, SHEET_PATH)
    print("existing rows:", len(existing), "new rows added:", len(rows))