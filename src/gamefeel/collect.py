"""Stage A: collect game data from the Steam and SteamSpy APIs."""
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
import os, json, requests, time

file_dir = Path(__file__).resolve().parents[2]
csv_path = file_dir / "data" / "raw" / "game ids.csv"

def csv_to_df(csv_path:Path):
    """Load a CSV file into a pandas DataFrame."""

    df = pd.read_csv(csv_path, index_col=0)

    return df

def get_game_ids(df: pd.DataFrame):
    """Get a list of game IDs from a DataFrame."""

    game_ids = df['id'].tolist()

    return game_ids

def fetch_one(game_id:int):
    """Fetch game data from the Steam Store API for a single game ID."""

    path = file_dir / "data" / "raw" / "games" / f"{game_id}.json"
    #establish the path to save the JSON file for the game data

    if path.exists(): #if the JSON file already exists, skip fetching the data
        print(f"Game ID {game_id} already exists. Skipping.")
        return path.read_text() #return the contents of the existing JSON file
    
    else: #if the JSON file does not exist, create the necessary directories and save the JSON file
        path.parent.mkdir(parents=True, exist_ok=True)

    url = f"https://store.steampowered.com/api/appdetails?appids={game_id}&cc=us&l=english" #make the request

    response = requests.get(url) 
    #make the request to the Steam Store API for the given game ID

    if response.status_code != 200:
        print(f"Failed to fetch data for game ID {game_id}. Status code: {response.status_code}")
        return None

    parsed_data = response.json() #parse the JSON response
    pull_record = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "url": response.url,
        "status_code": response.status_code,
        "body": parsed_data}
    json_data = json.dumps(pull_record, indent=2) #convert the pull record to a JSON string

    path.write_text(json_data) #save the JSON string to a file

    return json_data #return the JSON string


if __name__ == "__main__":
    df = csv_to_df(csv_path)
    game_ids = get_game_ids(df)
    json_data = fetch_one(game_ids[0]) #fetch data for the first game ID in the list

    





