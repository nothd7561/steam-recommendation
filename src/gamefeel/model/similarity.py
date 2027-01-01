"""Stage E: compute similarity between games."""
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from gamefeel.model.features import load_features, db_path, file_dir
from gamefeel.store.clean import load_clean_games

def block_similarity(matrix):
    """takes in a sparse matrix and outputs a numpy array of floats"""

    similarities = cosine_similarity(matrix)

    return similarities


def block_has_data(matrix):
    """takes in a sparse matrix returns a numpy array of true/false, one per game"""
    mask = matrix.getnnz(axis=1) > 0

    return mask

def pair_mask(array:np.ndarray):
    """takes in a true/false array, returns a true/false array only true when game i and game j both have data"""
    mask = array[:, None] * array[None, :]
    return mask

def block_scores(features):
    """Cosine similarity and pair mask for each block, as two dicts keyed by text, tags, attrs."""
    sims = {}
    masks = {}
    for name in ["text", "tags", "attrs"]:
        sims[name] = block_similarity(features[name])
        masks[name] = pair_mask(block_has_data(features[name]))
    return sims, masks

WEIGHTS = {"text": 1/3, "tags": 1/3, "attrs": 1/3}

def combine(sims, masks, weights):
    """Weighted average of the block similarities, using only blocks where both games have data."""
    shape = sims["text"].shape
    top = np.zeros(shape)
    bottom = np.zeros(shape)

    for name in sims:
        top += weights[name] * sims[name] * masks[name]
        bottom += weights[name] * masks[name]

    result = np.full(shape, np.nan)
    np.divide(top, bottom, out=result, where=bottom > 0)
    return result


def top_k(combined, app_ids, seed_id, k):
    """Best k matches for one seed game, as (app_id, score) tuples."""
    row = app_ids.index(seed_id)
    scores = combined[row]

    results = []
    for pos in np.argsort(scores)[::-1]:
        if pos == row or np.isnan(scores[pos]):
            continue
        results.append((app_ids[pos], float(scores[pos])))

    return results[:k]

def explain_pair(sims, masks, combined, app_ids, id_a, id_b):
    """Per-block similarity for one pair of games, plus the combined score."""
    i = app_ids.index(id_a)
    j = app_ids.index(id_b)

    blocks = {}
    for name in sims:
        blocks[name] = {
            "sim": float(sims[name][i][j]),
            "used": bool(masks[name][i][j]),
        }

    return {"blocks": blocks, "combined": float(combined[i][j])}

if __name__ == "__main__":
    features = load_features(file_dir / "data" / "processed" / "features")  # dict with 4 keys
    app_ids = features['app_ids']  # plain list with app ids
    names = load_clean_games(db_path)["name"]  # pd series, index is ids, values are game names

    sims, masks = block_scores(features)
    combined = combine(sims, masks, WEIGHTS)

    hand_picked = [1353230, 1817230, 2896260, 1154810, 1043810, 3495730]

    for seed in hand_picked:
        print()
        print("SEED:", names.loc[seed])
        rank = 1
        for app_id, score in top_k(combined, app_ids, seed, 10):
            print("  ", rank, names.loc[app_id], app_id, round(score, 3))
            rank += 1