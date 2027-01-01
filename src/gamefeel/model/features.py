"""Stage D: build features."""
import pandas as pd
from sklearn.feature_extraction import DictVectorizer
from gamefeel.store.clean import load_clean_games
from pathlib import Path
from sklearn.feature_extraction.text import TfidfTransformer, TfidfVectorizer
import sqlite3, math, json
from scipy.sparse import save_npz, load_npz
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

file_dir = Path(__file__).resolve().parents[3]
db_path = file_dir / "data" / "processed" / "games.db"

KEEP_CATEGORIES = {"single-player"}
STOP_WORDS = list(ENGLISH_STOP_WORDS.union({"ll", "ve", "re", "don"}))

def join_texts(df:pd.DataFrame):
    """Join the text columns into one column for NLP."""
    df["text"] = df["short_description_clean"].fillna("") + " " + df["about_clean"].fillna("")
    return df

def fit_text(df:pd.DataFrame):
    """Fit a TF-IDF vectorizer to the text column."""
    vectorizer = TfidfVectorizer(max_features=10000, stop_words=STOP_WORDS) #create the object for the tfidf vectorizer

    text_matrix = vectorizer.fit_transform(df["text"]) #fit the text column and transform it into a sparse matrix of TF-IDF features
    return vectorizer, text_matrix

def load_clean_tags(db_path: Path):
    """Returns a list of (app_id, tag, votes) tuples from the tags_clean table."""
    conn = sqlite3.connect(db_path)
    with conn:
        rows = conn.execute("SELECT app_id, tag, votes FROM tags_clean").fetchall()
    conn.close()

    return rows

def load_attributes(db_path: Path):
    """Load the genre and category rows, each a list of (app_id, description) tuples."""

    conn = sqlite3.connect(db_path)

    with conn:
        genre_rows = conn.execute("SELECT app_id, description FROM game_genres").fetchall()
        categories_rows = conn.execute("SELECT app_id, description FROM game_categories").fetchall()

    conn.close()
    return genre_rows, categories_rows #both are a list of tuples

def weights(vote, mode):
    """Turn a tag's vote count into a weight: binary (1 or 0), raw votes, or sqrt of votes."""
    if mode == 'binary':
        return 1 if vote > 0 else 0
    elif mode == 'raw':
        return vote
    elif mode == 'sqrt':
        return math.sqrt(vote)
    else:
        raise ValueError(f"Unknown mode: {mode}")

def build_tag_dicts(tag_rows, mode):
    """Build a dictionary of tags for each game, with weights based on the specified mode."""
    tag_dict = {}
    for app_id, tag, votes in tag_rows:
        weight = weights(votes, mode)
        if app_id not in tag_dict:
            tag_dict[app_id] = {}
        tag_dict[app_id][tag] = weight
    return tag_dict

def build_attribute_dicts(genre_rows:list, category_rows:list):
    """Build dictionaries of genres and categories for each game."""
    attribute_dict = {}

    for game_id, description in genre_rows:
        if game_id not in attribute_dict:
            attribute_dict[game_id] = {}
        attribute_dict[game_id]["genre:" + description.lower()] = 1

    for game_id, description in category_rows:
        if game_id not in attribute_dict:
            attribute_dict[game_id] = {}
        if description.lower() in KEEP_CATEGORIES:
            attribute_dict[game_id]["category:" + description.lower()] = 1

    return attribute_dict


def build_tag_matrix(df, tag_dict):
    """Turn {app_id: {feature: weight}} into a TF-IDF matrix, one row per game in df order.

    Uses DictVectorizer then TfidfTransformer; used for both the tags and the attrs blocks.
    """
    ordered = [tag_dict.get(a, {}) for a in df.index]

    dv = DictVectorizer()
    tfidf = TfidfTransformer()

    counts = dv.fit_transform(ordered)
    tag_matrix = tfidf.fit_transform(counts)

    return dv, tfidf, tag_matrix

def build_features(db_path, tag_mode="binary"):
    df = load_clean_games(db_path)
    df = join_texts(df)
    vectorizer, text_matrix = fit_text(df)

    tag_rows = load_clean_tags(db_path)
    tag_dict = build_tag_dicts(tag_rows, tag_mode)
    dv, _, tag_matrix = build_tag_matrix(df, tag_dict)

    genre_rows, category_rows = load_attributes(db_path)
    attr_dict = build_attribute_dicts(genre_rows, category_rows)
    dv_a, _, attr_matrix = build_tag_matrix(df, attr_dict)

    return {
        "app_ids": [int(a) for a in df.index],
        "text": text_matrix,
        "tags": tag_matrix,
        "attrs": attr_matrix,
        "names": {
            "text": vectorizer.get_feature_names_out().tolist(),
            "tags": dv.feature_names_,
            "attrs": dv_a.feature_names_,
        },
    }


def save_features(features, out_dir):
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)

    with open(folder / "app_ids.json", "w") as f:
        json.dump(features["app_ids"], f)
    with open(folder / "feature_names.json", "w") as f:
        json.dump(features["names"], f)
    save_npz(folder / "text.npz", features["text"])
    save_npz(folder / "tags.npz", features["tags"])
    save_npz(folder / "attrs.npz", features["attrs"])


def load_features(out_dir):
    folder = Path(out_dir)

    with open(folder / "app_ids.json", "r") as f:
        app_ids = json.load(f)
    with open(folder / "feature_names.json", "r") as f:
        names = json.load(f)

    text = load_npz(folder / "text.npz")
    tags = load_npz(folder / "tags.npz")
    attrs = load_npz(folder / "attrs.npz")

    return {"app_ids": app_ids, "text": text, "tags": tags, "attrs": attrs, "names": names}


if __name__ == "__main__":

    out_dir = file_dir / "data" / "processed" / "features"

    built = build_features(db_path)
    save_features(built, out_dir)
    loaded = load_features(out_dir)

    for name in ["text", "tags", "attrs"]:
        print(name, loaded[name].shape, "cells that differ:", (built[name] != loaded[name]).nnz)

    print("app_ids", loaded["app_ids"])
    print("app_ids equal:", loaded["app_ids"] == built["app_ids"])
    for name in ["text", "tags", "attrs"]:
        print(name, "names:", len(loaded["names"][name]), "columns:", loaded[name].shape[1])
    print("names equal:", loaded["names"] == built["names"])