from pathlib import Path
import json
import random
import sqlite3
import pandas as pd
from gamefeel.store.clean import load_clean_games

file_dir = Path(__file__).resolve().parents[3]
db_path = file_dir / 'data' / 'processed' / 'games.db'


def eligible_ids(df, min_reviews, exclude):
    """The goal is to create a list of eligible games for comparison"""
    mask = (df["n_reviews"] >= min_reviews) & ~df.index.isin(exclude)
    #filter the dataframe to only include games that have more than a certain number of reviews, and that aren't in the exclude category

    ids = [] #initialize an empty list to store the ids in
 
    for app_id in df.index[mask]: #loop over each game in the filtered df
        ids.append(int(app_id)) #add each game id to the list
    ids.sort() #sort the ids by numerical order

    return ids

def draw_seeds(eligible, n, rng_seed=42):
    rng = random.Random(rng_seed) #create a random object
    return rng.sample(eligible, n) #choose a randomized sample from the eligible games

def save_seeds(dev, test, rejected, meta, path):

    seed_dict = {'dev': dev, 'test': test, 'rejected':rejected, 'meta':meta} #create a seed dictionary
    path.parent.mkdir(parents=True, exist_ok=True) #check if the file exists before creating
    
    with open(path, "w") as file:
        json.dump(seed_dict, file, indent=4) #create the json file out of the dict
    return seed_dict


if __name__ == "__main__":
    # import and load the cleaned table the same way similarity.py's main does
    df = load_clean_games(db_path)

    hand_picked = [1353230, 1817230, 2896260, 1154810, 1043810, 3495730]

    eligible = eligible_ids(df, 50, hand_picked)
    print("eligible:", len(eligible))

    drawn = draw_seeds(eligible, 30)
    for app_id in drawn:
        print(app_id, df.loc[app_id, "name"])

    rejected_ids = [104900, 1945760, 1946430, 1920390, 1928090, 1943420]

    keep = []
    for app_id in drawn:
        if app_id not in rejected_ids:
            keep.append(app_id)

    dev = hand_picked + keep[:4]
    test = keep[4:24]
    print(len(dev), len(test))
    meta = {"rng_seed": 42, "min_reviews": 50, "eligible": len(eligible), "pool_size": len(df)}
    save_seeds(dev, test, rejected_ids, meta, file_dir / "eval" / "seeds.json")