"""Stage F4: each method turns a seed game into a list of up to 10 recommended app ids."""
import json
import random

import numpy as np

from gamefeel.model.features import load_features, db_path, file_dir
from gamefeel.store.clean import load_clean_games
from gamefeel.model.similarity import (
    block_similarity, block_has_data, pair_mask, combine, top_k, WEIGHTS,
)

SEEDS_PATH = file_dir / "eval" / "seeds.json"
OUT_PATH = file_dir / "eval" / "recommendations.json"
K = 10

# weight variants of v1_combined, to see how much each block matters
VARIANT_WEIGHTS = {
    "v1_tags_heavy": {"text": 0.2, "tags": 0.6, "attrs": 0.2},
    "v1_no_attrs": {"text": 0.3, "tags": 0.7, "attrs": 0.0},
}


def top_ids(score_matrix, app_ids, seed_id, k):
    """Takes a (n, n) score array, returns just the app ids of the best k matches."""
    ids = []
    for app_id, score in top_k(score_matrix, app_ids, seed_id, k):
        ids.append(app_id)
    return ids


def masked(sim, mask):
    """Blank out (NaN) the pairs where a block has no data, so top_k skips them."""
    return np.where(mask, sim, np.nan)


def popularity_method(df, seed_id, k):
    """The k games with the most total reviews, skipping the seed. Same list for every seed."""
    ordered = df["n_reviews"].sort_values(ascending=False)
    ids = []
    for app_id in ordered.index:
        if app_id == seed_id:
            continue
        ids.append(int(app_id))
        if len(ids) == k:
            break
    return ids


def random_method(app_ids, seed_id, k):
    """k random games, skipping the seed. Seeded by the seed id so reruns give the same list."""
    candidates = []
    for app_id in app_ids:
        if app_id != seed_id:
            candidates.append(app_id)
    rng = random.Random(seed_id)
    return rng.sample(candidates, k)


def build_recommendations(df, features, seed_ids, k=K):
    """Returns {method_name: {seed_id_as_text: [app ids]}} for every method and seed."""
    app_ids = features["app_ids"]

    sims = {}
    masks = {}
    for name in ["text", "tags", "attrs"]:
        sims[name] = block_similarity(features[name])
        masks[name] = pair_mask(block_has_data(features[name]))
    combined = combine(sims, masks, WEIGHTS)

    combined_variants = {}
    for name in VARIANT_WEIGHTS:
        combined_variants[name] = combine(sims, masks, VARIANT_WEIGHTS[name])

    methods = {
        "v1_combined": {},
        "text_only": {},
        "tags_only": {},
        "attrs_only": {},
        "popularity": {},
        "random": {},
    }
    for name in VARIANT_WEIGHTS:
        methods[name] = {}

    for seed in seed_ids:
        key = str(seed)  # json keys must be text
        methods["v1_combined"][key] = top_ids(combined, app_ids, seed, k)
        methods["text_only"][key] = top_ids(masked(sims["text"], masks["text"]), app_ids, seed, k)
        methods["tags_only"][key] = top_ids(masked(sims["tags"], masks["tags"]), app_ids, seed, k)
        methods["attrs_only"][key] = top_ids(masked(sims["attrs"], masks["attrs"]), app_ids, seed, k)
        methods["popularity"][key] = popularity_method(df, seed, k)
        methods["random"][key] = random_method(app_ids, seed, k)
        for name in VARIANT_WEIGHTS:
            methods[name][key] = top_ids(combined_variants[name], app_ids, seed, k)

    return methods


def save_recommendations(methods, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as file:
        json.dump(methods, file, indent=4)


if __name__ == "__main__":
    with open(SEEDS_PATH, "r") as file:
        seeds = json.load(file)
    seed_ids = seeds["dev"] + seeds["test"]

    df = load_clean_games(db_path)
    features = load_features(file_dir / "data" / "processed" / "features")

    methods = build_recommendations(df, features, seed_ids)
    save_recommendations(methods, OUT_PATH)

    # quick check: how many seeds got fewer than 10 results per method
    for method_name in methods:
        short = 0
        for key in methods[method_name]:
            if len(methods[method_name][key]) < K:
                short += 1
        print(method_name, "seeds:", len(methods[method_name]), "short lists:", short)

    # example: Bomb Rush Cyberfunk, first 3 results for each method
    example = "1353230"
    for method_name in methods:
        print()
        print(method_name)
        for app_id in methods[method_name][example][:3]:
            print("   ", df.loc[app_id, "name"])