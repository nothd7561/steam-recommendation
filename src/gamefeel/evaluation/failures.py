"""Stage F7: why did V1 miss a seed? Look at the good games other methods found."""
import json

from gamefeel.model.features import load_features, db_path, file_dir
from gamefeel.store.clean import load_clean_games
from gamefeel.model.similarity import (
    block_similarity, block_has_data, pair_mask, combine, explain_pair, WEIGHTS,
)
from gamefeel.evaluation.methods import top_ids
from gamefeel.evaluation.evaluate import load_judgments, grades_for, hit_at_k, eval_dir

BLOCKS = ["text", "tags", "attrs"]


def build_scores(features):
    sims = {}
    masks = {}
    for name in BLOCKS:
        sims[name] = block_similarity(features[name])
        masks[name] = pair_mask(block_has_data(features[name]))
    combined = combine(sims, masks, WEIGHTS)
    return sims, masks, combined


def good_games(recs, method, seed_id, judgments, threshold=2):
    """Games this method recommended for the seed that you graded at or above the threshold."""
    good = []
    for game_id in recs[method][str(seed_id)]:
        if judgments[(seed_id, game_id)] >= threshold:
            good.append(game_id)
    return good


def rank_of(game_id, ranking):
    """1-based position of the game in a full ranking, or None."""
    for position, other in enumerate(ranking, start=1):
        if other == game_id:
            return position
    return None


def shared_features(matrix, i, j, names, n=5):
    """The n features that contribute most to the similarity of rows i and j."""
    product = matrix[i].multiply(matrix[j]).tocoo()
    pairs = []
    for col, value in zip(product.col, product.data):
        pairs.append((float(value), names[col]))
    pairs.sort(reverse=True)

    result = []
    for value, name in pairs[:n]:
        result.append((name, round(value, 3)))
    return result


def show_pair(seed_id, game_id, features, sims, masks, combined, game_names):
    app_ids = features["app_ids"]
    i = app_ids.index(seed_id)
    j = app_ids.index(game_id)
    result = explain_pair(sims, masks, combined, app_ids, seed_id, game_id)

    print("   ", game_names.loc[game_id], "| combined", round(result["combined"], 3))
    for block in BLOCKS:
        info = result["blocks"][block]
        if info["used"]:
            top = shared_features(features[block], i, j, features["names"][block])
            print("       ", block, round(info["sim"], 3), top)
        else:
            print("       ", block, "skipped")


if __name__ == "__main__":
    features = load_features(file_dir / "data" / "processed" / "features")
    app_ids = features["app_ids"]
    game_names = load_clean_games(db_path)["name"]
    sims, masks, combined = build_scores(features)

    with open(eval_dir / "seeds.json", "r") as file:
        seeds = json.load(file)
    with open(eval_dir / "recommendations.json", "r") as file:
        recs = json.load(file)
    judgments = load_judgments(eval_dir / "judgments.csv")

    # seeds where V1 got no grade-2 game in its top 10
    failed = []
    for seed in seeds["dev"]:
        grades = grades_for(recs["v1_combined"][str(seed)], seed, judgments)
        if hit_at_k(grades) == 0:
            failed.append(seed)

    for seed in failed:
        print()
        print("=" * 60)
        print("FAILED SEED:", game_names.loc[seed])
        ranking = top_ids(combined, app_ids, seed, len(app_ids))

        print("V1's top 3:")
        for game_id in recs["v1_combined"][str(seed)][:3]:
            show_pair(seed, game_id, features, sims, masks, combined, game_names)

        print("Good games (grade 2) that other methods found:")
        for method in ["tags_only", "text_only", "attrs_only", "popularity"]:
            for game_id in good_games(recs, method, seed, judgments):
                print(" ", method, "| V1 rank:", rank_of(game_id, ranking))
                show_pair(seed, game_id, features, sims, masks, combined, game_names)