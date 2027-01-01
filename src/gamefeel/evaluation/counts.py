import json
import pandas as pd
from gamefeel.evaluation.evaluate import eval_dir

sheet = pd.read_csv(eval_dir / "judgments.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
with open(eval_dir / "seeds.json", "r") as file:
    seeds = json.load(file)

counts = {"dev": {}, "test": {}}
totals = {"dev": 0, "test": 0}
for index, row in sheet.iterrows():
    seed = int(row["seed_id"])
    if seed in seeds["dev"]:
        group = "dev"
    else:
        group = "test"
    grade = row["grade"].strip().lower()
    totals[group] += 1
    counts[group][grade] = counts[group].get(grade, 0) + 1

print(totals)
print(counts)