"""Stage E: compute similarity between games."""
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from gamefeel.features import load_features, db_path, file_dir
from gamefeel.clean import load_clean_games

features = load_features(file_dir / "data" / "processed" / "features") #dict with 4 keys
app_ids = features['app_ids'] #plain list with app ids
names = load_clean_games(db_path)["name"] #pd series, index is ids, values are game names

def block_similarity(matrix):
    """takes in a sparse matrix and outputs a numpy array of floats"""

    similarities = cosine_similarity(matrix)

    return similarities


def block_has_data(matrix):
    """takes in a sparse matrix returns a numpy array of true/false, 6 values"""
    mask = matrix.getnnz(axis=1) > 0

    return mask

def pair_mask(has_data:bool):
    """takes in a true/false array, returns a true/false array only true when game i and game j both have data"""
    a[:, None] * a[None, :]
if __name__ == "__main__":
