"""Stage C: clean raw data."""
import re, html
from datetime import datetime
from pathlib import Path
import pandas as pd
import sqlite3

similarity_dict = {'cartoony' : 'cartoon',
                   'comedy' : 'funny'}

def clean_tags(pairs:list):
    """Clean the tags in the list of (tag, count) pairs."""
    results = {}

    for pair in pairs:
        key, value = pair
        key = key.lower().strip() #get rid of whitespace and lowercase the tag

        key = similarity_dict.get(key, key) #replace the tag with its synonym if it exists in the similarity_dict

        if key in results:
            results[key] = max(results[key], value) #if the tag already exists in the results, take the maximum count
        else:
            results[key] = value #if the tag does not exist in the results, add it with its count

    return list(results.items())

def clean_text(raw:str):
    """Clean the text by removing newlines and extra whitespace."""
    if raw is None:
        return ""
    
    no_tags = re.sub(r"<[^>]+>", " ", raw)   # tags become a space, so words don't fuse
    unescaped = html.unescape(no_tags)   # &quot; becomes "

    return " ".join(unescaped.split()) 

def review_rate(positive:int, negative:int):
    """Calculate the review rate as a percentage of positive reviews."""
    if positive is None or negative is None: #accounts for empty values of reviews
        return (None, None)

    total_reviews = positive + negative
    if total_reviews == 0:
        return (0, None)  # Avoid division by zero; return None for the rate if there are no reviews

    rate = (positive / total_reviews)  #calculate the percentage of positive reviews
    return (total_reviews, rate)

def parse_release_date(raw:str):
    """Parse the release date from a string."""
    if not raw:
        return None

    try:
        # Try to parse the date in the format "MMM DD, YYYY"
        return datetime.strptime(raw, "%b %d, %Y").date().isoformat()
    except ValueError:
        return None  # Return None if the date format is not as expected

CLEAN_SCHEMA = """
    CREATE TABLE IF NOT EXISTS games_clean (
        app_id                  INTEGER PRIMARY KEY,
        name                    TEXT,
        short_description_clean TEXT,
        about_clean             TEXT,
        release_date            TEXT,      -- ISO "2023-08-18", NULL if unparsed
        is_free                 INTEGER,
        recommendations_total   INTEGER,
        metacritic_score        INTEGER,
        price_initial_cents     INTEGER,
        n_reviews               INTEGER,   -- NULL if no SteamSpy data
        rate                    REAL       -- NULL if no reviews, never 0 for "none"
    )
"""

def create_clean_tables(conn):
    """Drop and recreate the clean tables so every run starts empty."""
    conn.execute("DROP TABLE IF EXISTS games_clean")
    conn.execute(CLEAN_SCHEMA)

def load_clean_games(db_path: Path):
    """Build a DataFrame from the clean tables."""
    conn = sqlite3.connect(db_path)
    with conn:
        df = pd.read_sql_query("SELECT * FROM games_clean", conn, index_col="app_id")
    conn.close()
    return df

def build_clean_df(db_path):
    conn = sqlite3.connect(db_path)
    with conn:
        create_clean_tables(conn)
        rows = conn.execute(
            "SELECT app_id, name, short_description, about_the_game, "
            "release_date_raw, is_free, recommendations_total, "
            "metacritic_score, price_initial_cents, ss_positive, ss_negative "
            "FROM games"
        ).fetchall()
        for (app_id, name, short_desc, about, release_raw, is_free,
             rec_total, metacritic, price, pos, neg) in rows:
            n_reviews, rate = review_rate(pos, neg)
            conn.execute(
                "INSERT INTO games_clean VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (app_id, name, clean_text(short_desc), clean_text(about),
                 parse_release_date(release_raw), is_free, rec_total,
                 metacritic, price, n_reviews, rate),
            )
    conn.close()


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    build_clean_df(root / "data" / "processed" / "games.db")
    print(load_clean_games(root / "data" / "processed" / "games.db"))