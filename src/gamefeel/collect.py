"""Stage A: collect game data from the Steam and SteamSpy APIs."""
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
import os, json, requests, time

file_dir = Path(__file__).resolve().parents[2]

def csv_to_df(csv_path:Path):
    """Load a CSV file into a pandas DataFrame."""

    df = pd.read_csv(csv_path, index_col=0)

    return df

def get_game_ids(df: pd.DataFrame):
    """Get a list of game IDs from a DataFrame."""

    game_ids = df['id'].tolist()

    return game_ids

def get_with_retry(url:str):
    """Make a GET request to a URL with retries and exponential backoff."""

    for attempt in range(1,6):
        try:
            response = requests.get(url, timeout=30)
            time.sleep(1.5)  # Sleep for 1.5 seconds between requests to avoid rate limiting
            response.raise_for_status()  #raise an exception for HTTP errors
            return response
        
        except requests.exceptions.RequestException as e:
            print(f"Attempt {attempt} failed: {e}")
            if attempt < 5:
                time.sleep(2 ** attempt)  #exponential backoff
            else:
                print("Max retries reached. Giving up.")
                return None

def fetch_one(game_id: int, raw_dir: Path = file_dir / "data" / "raw" / "games"):
    """Fetch game data from the Steam Store API for a single game ID."""

    path = raw_dir / f"{game_id}.json"
    #establish the path to save the JSON file for the game data

    if path.exists(): #if the JSON file already exists, skip fetching the data
        print(f"Game ID {game_id} already exists. Skipping.")
        loaded_data = json.loads(path.read_text()) #load the existing JSON file to ensure it's valid
        label = 'cached'
        return label, loaded_data #return the label and the loaded data
    
    else: #if the JSON file does not exist, create the necessary directories and save the JSON file
        path.parent.mkdir(parents=True, exist_ok=True)

    url = f"https://store.steampowered.com/api/appdetails?appids={game_id}&cc=us&l=english" #make the request

    response = get_with_retry(url)
    #make the request to the Steam Store API for the given game ID, timeout after 30 seconds if no response is received

    if response is None or response.status_code != 200:
        print(f"Failed to fetch data for game ID {game_id}. Status code: {response.status_code if response else 'No response'}")
        return "failed", None #return "failed" and None if the request was unsuccessful

    parsed_data = response.json() #parse the JSON response
    pull_record = { #a dictionary to store the fetched data and metadata
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "url": response.url,
        "status_code": response.status_code,
        "body": parsed_data}
    
    json_data = json.dumps(pull_record, indent=2) #convert the pull record to a JSON string

    path.write_text(json_data) #save the JSON string to a file

    if parsed_data.get(str(game_id), {}).get("success") is True:
        print(f"Fetched data for game ID {game_id} and saved to {path}.")
        label = 'fetched'
    else:
        print(f"Fetched data for game ID {game_id}, but the API response indicates failure. Saved to {path}.")
        label = 'unavailable'

    return label, pull_record #return the label and the pull record


if __name__ == "__main__":
    csv_path = file_dir / "data" / "raw" / "game ids.csv"
    df = csv_to_df(csv_path)
    game_ids = get_game_ids(df)
    label, pull_record = fetch_one(9999999, ) 
    print(label)

    





