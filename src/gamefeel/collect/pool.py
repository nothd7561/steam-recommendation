"""Stage A: build the pool of game ids from the SteamSpy all pages."""
import json
from pathlib import Path

file_dir = Path(__file__).resolve().parents[3]
SEED_IDS = [1353230, 1817230, 2896260, 1154810, 1043810, 3495730]
POOL_PATH = file_dir / 'data' / 'processed' / 'pools.json'

def load_pages(raw_dir: Path):
    """Load all the collected game json files, and create a list of dicts"""
    pages = []

    for file_path in sorted(raw_dir.glob("*.json"), key=lambda p: int(p.stem)): #loop over the files in the folder directory
        with open(file_path, "r") as file: #open each json
            data = json.load(file) #load each json contents into a dictionary
        pages.append(data['body']) #append the dictionaries to the pages list

    return pages

def merge_pages(pages:list):
    """Merge the games from the pages into one big dict, getting rid of duplicates"""
    merged_pages = {} #create an empty dict to store the results

    for page in pages: #loop over every dict in the list
        merged_pages.update(page) #add every key value pair to the created dict, replacing it with the later version

    return merged_pages

def passes(record, min_reviews: int):
    """Takes the info for a game, tests it against 3 conditions and determines whether it passes, returns a bool"""

    if record.get("appid") == 999999:
        return False
    if not record.get("name"):
        return False
    if (record.get("positive", 0) + record.get("negative", 0)) < min_reviews:
        return False
    else:
        return True

def build_pool(raw_dir, min_reviews, seeds, out_path=POOL_PATH):
    pages = load_pages(raw_dir)
    merged_pages = merge_pages(pages)

    pool = set()

    for record in merged_pages.values():
        if passes(record, min_reviews) is True:
            pool.add(int(record["appid"]))

    pool.update(seeds)

    final_pool = sorted(pool)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w") as file:
        json.dump(final_pool, file, indent=4)
    return final_pool

def floor_report(game_dict:dict, floors:list):
    counter = {}
    for floor in floors:
        passed = 0
        for game in game_dict.values():
            if passes(game, floor):
                passed += 1
        counter[floor] = passed

    return counter


if __name__ == "__main__":
    pages_dir = file_dir / "data" / "raw" / "steamspy_all"

    # tiny test with made-up records: 3, 60 and 900 reviews
    fake = {
        "1": {"appid": 1, "name": "A", "positive": 2, "negative": 1},
        "2": {"appid": 2, "name": "B", "positive": 50, "negative": 10},
        "3": {"appid": 3, "name": "C", "positive": 800, "negative": 100},
    }
    print("test:", floor_report(fake, [0, 50]))   # expect {0: 3, 50: 2}

    # real run on the pages you have
    pool = build_pool(pages_dir, 10, SEED_IDS)
    print("pool size:", len(pool))
    print("seeds in pool:", [seed in pool for seed in SEED_IDS])   # expect six True

    game_dict = merge_pages(load_pages(pages_dir))
    print("floor report:", floor_report(game_dict, [0, 10, 50, 200, 1000]))
    for appid in ["440", "578080", "1172470", "252490", "271590"]:
        print(appid, appid in game_dict)