"""Stage C: clean raw data."""
import re, html
from datetime import datetime
from pathlib import Path
import pandas as pd
import sqlite3

#synonym map for tags, keys have to be lowercase because it's applied after lowercasing
#any tag not listed here stays its own tag
similarity_dict = {'cartoony' : 'cartoon',
                   'comedy' : 'funny'}

def clean_tags(pairs:list):
    """Clean one game's list of (tag, votes) pairs.

    Lowercases and strips each tag, maps synonyms through similarity_dict,
    and merges tags that end up with the same name by keeping the larger
    vote count. Returns a list of (tag, votes) pairs, one per tag.
    """
    results = {} #cleaned tag -> votes, a dict so each tag only shows up once

    for pair in pairs:
        key, value = pair #key is the tag, value is its vote count
        key = key.lower().strip() #get rid of whitespace and lowercase the tag, so tags that only differ by case or spaces match

        key = similarity_dict.get(key, key) #replace the tag with its synonym if it's in similarity_dict, otherwise keep it as is

        if key in results:
            results[key] = max(results[key], value) #tag already seen (two tags merged into one), keep the bigger count so votes aren't double counted
        else:
            results[key] = value #first time seeing this tag, add it with its count

    return list(results.items()) #back to a list of (tag, votes) pairs, ready to insert

def clean_text(raw:str):
    """Turn raw store HTML into plain text.

    Strips HTML tags, decodes entities like &quot;, and collapses all
    whitespace (newlines included) into single spaces. Returns "" for None.
    """
    if raw is None:
        return "" #missing text becomes an empty string so later steps don't have to handle None

    no_tags = re.sub(r"<[^>]+>", " ", raw)   #html tags become a space, so the words on either side don't fuse together
    unescaped = html.unescape(no_tags)   #decode html entities, &quot; becomes " and &amp; becomes &

    return " ".join(unescaped.split()) #split on any whitespace and rejoin with single spaces, gets rid of newlines and repeated spaces

def review_rate(positive:int, negative:int):
    """Return (n_reviews, rate) from the SteamSpy positive and negative counts.

    rate is the fraction of positive reviews, between 0 and 1 (not a
    percentage). Returns (None, None) if either count is missing, and
    (0, None) if both counts are 0, so "no reviews" never becomes a 0% rate.
    """
    if positive is None or negative is None: #counts are NULL when the game has no SteamSpy file, nothing to compute
        return (None, None)

    total_reviews = positive + negative #total reviews SteamSpy counted
    if total_reviews == 0:
        return (0, None)  #avoid dividing by zero, rate is None (missing) instead of 0 because 0 would mean every review was negative

    rate = (positive / total_reviews)  #fraction of positive reviews, between 0 and 1
    return (total_reviews, rate)

def parse_release_date(raw:str):
    """Parse a store date like "Aug 18, 2023" into ISO format ("2023-08-18").

    Returns None if the date is missing or in any other format.
    """
    if not raw:
        return None #missing or empty date

    try:
        #try the store's usual "MMM DD, YYYY" format, %b is the short month name
        return datetime.strptime(raw, "%b %d, %Y").date().isoformat()
    except ValueError:
        return None  #any other format becomes None instead of crashing the whole build

#one row per game, the cleaned version of the raw games table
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
        n_reviews               INTEGER,   -- NULL if no SteamSpy file, 0 if SteamSpy has 0 positive and 0 negative
        rate                    REAL       -- fraction 0 to 1, NULL if no reviews, never 0 for "none"
    )
"""

#one row per game per cleaned tag
TAGS_CLEAN_SCHEMA = """
    CREATE TABLE IF NOT EXISTS tags_clean (
        app_id INTEGER,
        tag    TEXT,      -- lowercased, stripped, synonyms merged by clean_tags
        votes  INTEGER,   -- max of the merged tags' votes
        PRIMARY KEY (app_id, tag)
    )
"""

def create_clean_tables(conn):
    """Drop and recreate the clean tables so every run starts empty."""
    conn.execute("DROP TABLE IF EXISTS games_clean") #drop first so rows from an old run don't stick around
    conn.execute(CLEAN_SCHEMA)
    conn.execute("DROP TABLE IF EXISTS tags_clean") #same for the tags table
    conn.execute(TAGS_CLEAN_SCHEMA)

def load_clean_games(db_path: Path):
    """Load the games_clean table into a DataFrame indexed by app_id."""
    conn = sqlite3.connect(db_path)
    with conn: #with conn only handles the transaction, it doesn't close the connection
        df = pd.read_sql_query("SELECT * FROM games_clean", conn, index_col="app_id")
    conn.close() #so close it here
    return df

def build_clean(db_path):
    """Build games_clean and tags_clean from the raw tables in games.db."""
    conn = sqlite3.connect(db_path)
    with conn: #one transaction, commits at the end or rolls everything back if something fails
        create_clean_tables(conn) #start from empty clean tables
        #pull the raw columns that get cleaned or carried over
        rows = conn.execute(
            "SELECT app_id, name, short_description, about_the_game, "
            "release_date_raw, is_free, recommendations_total, "
            "metacritic_score, price_initial_cents, ss_positive, ss_negative "
            "FROM games"
        ).fetchall()
        for (app_id, name, short_desc, about, release_raw, is_free,
             rec_total, metacritic, price, pos, neg) in rows:
            n_reviews, rate = review_rate(pos, neg) #pos and neg are the SteamSpy counts
            #insert one cleaned game, values have to be in the same order as the games_clean columns
            conn.execute(
                "INSERT INTO games_clean VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (app_id, name, clean_text(short_desc), clean_text(about),
                 parse_release_date(release_raw), is_free, rec_total,
                 metacritic, price, n_reviews, rate),
            )

        #tags: group the raw rows per game first, because clean_tags only merges
        #synonyms inside one game's list
        tag_rows = conn.execute(
            "SELECT app_id, tag, votes FROM game_tags ORDER BY app_id"
        ).fetchall()
        tags_by_game = {}  #app_id -> list of (tag, votes)
        for app_id, tag, votes in tag_rows:
            tags_by_game.setdefault(app_id, []).append((tag, votes)) #make an empty list the first time a game shows up, then add the tag

        for app_id, pairs in tags_by_game.items():
            for tag, votes in clean_tags(pairs): #clean one game's tags at a time, then insert each cleaned tag
                conn.execute(
                    "INSERT INTO tags_clean (app_id, tag, votes) VALUES (?, ?, ?)",
                    (app_id, tag, votes),
                )
    conn.close() #with conn doesn't close it, so close it here


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3] #project root, same way collect.py and db.py find it
    db_path = root / "data" / "processed" / "games.db"

    build_clean(db_path)
    print(load_clean_games(db_path)) #show the cleaned games table

    #quick checks on tags_clean
    conn = sqlite3.connect(db_path)
    print("tags_clean rows:", conn.execute(
        "SELECT COUNT(*) FROM tags_clean").fetchone()[0])
    #funny and comedy should come out as a single funny row
    print("TBW funny/comedy:", conn.execute(
        "SELECT tag, votes FROM tags_clean "
        "WHERE app_id = 1043810 AND tag IN ('funny', 'comedy')").fetchall())
    #should be an empty list, clean_tags strips every tag
    print("untrimmed tags:", conn.execute(
        "SELECT tag FROM tags_clean WHERE tag != TRIM(tag)").fetchall())
    conn.close()
