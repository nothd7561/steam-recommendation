"""Stage F: evaluate recommendations."""
import json, math, statistics, sys
import pandas as pd
from pathlib import Path
import seaborn as sns

file_dir = Path(__file__).resolve().parents[3]
eval_dir = file_dir / 'eval'

def hit_at_k(grades, k:int = 10, threshold=2):
    """1 if any of the top k grades is at or above the threshold, else 0."""
    top_k = grades[:k]

    for grade in top_k:
        if grade >= threshold:
            return 1

    return 0

def reciprocal_rank(grades, k:int = 10, threshold=2):
    """1 / rank of the first top-k grade at or above the threshold, 0 if there is none."""
    top_k = grades[:k]

    for position, grade in enumerate(top_k, start=1):
        if grade >= threshold:
            return 1 / position

    return 0

def precision_at_k(grades, k:int=10, threshold=2):
    """Share of the top k at or above the threshold; always divides by k, even for shorter lists."""
    top_k = grades[:k]
    counts = 0

    for grade in top_k:
        if grade >= threshold:
            counts += 1

    return counts / k

def load_judgments(path:Path):
    '''takes in the judgements csv and returns a dict with grades as ints'''
    judgments = {}
    judgments_csv = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig") #read the csv into a df

    for index, row in judgments_csv.iterrows(): #loop over the df rows
        grade_text = row["grade"].strip().lower()
        if grade_text == "":
            continue
        if grade_text == "x":
            value = 0
        else:
            value = int(grade_text)
        if value not in (0, 1, 2): #only 0, 1, 2 are real grades, anything else is a typo
            raise ValueError("bad grade " + repr(row["grade"]) + " in row " + str(index)
                             + ": seed " + row["seed_id"] + ", game " + row["game_id"])
        key = (int(row["seed_id"]), int(row["game_id"]))
        judgments[key] = value

    return judgments

def grades_for(ranked_ids:list, seed_id:int, judgments:dict):
    '''takes the ranked game ids for one seed and returns their grades in the same order.

    raises KeyError if a (seed, game) pair isn't in judgments (ungraded).
    '''

    grades = []

    for game_id in ranked_ids:
        value = judgments[(seed_id, game_id)]
        grades.append(value)

    return grades

def score_methods(recs_for_method:dict, seed_ids:list, judgments:dict, metric, k:int, threshold:int):
    """One metric value per seed, in seed_ids order, for one method's recommendations."""
    method_scores = []

    for seed in seed_ids:
        ranked_ids = recs_for_method[str(seed)]            # str() because the JSON keys are text
        grades = grades_for(ranked_ids, seed, judgments)
        value = metric(grades, k, threshold)
        method_scores.append(value)

    return method_scores

def mean_and_se(values):
    """Mean and standard error of the mean; se is 0.0 with fewer than 2 values."""
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    se = statistics.stdev(values) / math.sqrt(n)
    return mean, se


def results_table(recs, seed_ids, judgments, threshold, k=10):
    """One row per method: mean and se of hit rate, MRR and precision over the seeds."""
    rows = []
    for method in recs:
        hits = score_methods(recs[method], seed_ids, judgments, hit_at_k, k, threshold)
        rrs = score_methods(recs[method], seed_ids, judgments, reciprocal_rank, k, threshold)
        precs = score_methods(recs[method], seed_ids, judgments, precision_at_k, k, threshold)

        hit_mean, hit_se = mean_and_se(hits)
        rr_mean, rr_se = mean_and_se(rrs)
        prec_mean, prec_se = mean_and_se(precs)

        rows.append({
            "method": method,
            "hit_rate": hit_mean,
            "hit_se": hit_se,
            "mrr": rr_mean,
            "mrr_se": rr_se,
            "precision": prec_mean,
            "precision_se": prec_se,
        })

    return pd.DataFrame(rows)


def win_tie_loss(values_a, values_b):
    """Seed by seed: how often a beats b, ties b, loses to b."""
    wins = 0
    ties = 0
    losses = 0
    for a, b in zip(values_a, values_b):
        if a > b:
            wins += 1
        elif a == b:
            ties += 1
        else:
            losses += 1
    return wins, ties, losses


def seed_names(path):
    """{seed_id: seed_name}, read from the judgments csv."""
    names = {}
    table = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    for index, row in table.iterrows():
        names[int(row["seed_id"])] = row["seed_name"]
    return names


def per_seed_table(recs, seed_ids, judgments, method_names, names, k=10, threshold=2):
    """One row per seed: for each method, the strict hit (1/0) and the grades in ranked order."""
    rows = []
    for seed in seed_ids:
        row = {"seed": names[seed]}
        for method in method_names:
            ranked_ids = recs[method][str(seed)]
            grades = grades_for(ranked_ids, seed, judgments)
            row[method + "_hit"] = hit_at_k(grades, k, threshold)
            row[method + "_grades"] = str(grades)
        rows.append(row)
    return pd.DataFrame(rows)


def run_report(group):
    with open(eval_dir / "seeds.json", "r") as file:
        seeds = json.load(file)
    with open(eval_dir / "recommendations.json", "r") as file:
        recs = json.load(file)
    if group == "test":
        keep = ["v1_combined", "tags_only", "popularity"]
        recs_used = {}
        for name in keep:
            recs_used[name] = recs[name]
        recs = recs_used

    judgments = load_judgments(eval_dir / "judgments.csv")
    seed_ids = seeds[group]
    print("group:", group, "seeds:", len(seed_ids))

    # the two tables
    for threshold, label in [(2, "strict (grade 2 counts)"), (1, "lenient (grade 1 or 2 counts)")]:
        table = results_table(recs, seed_ids, judgments, threshold)
        print()
        print(label)
        print(table.round(3).to_string(index=False))

    # seed by seed: V1 against every other method, strict hit rate
    v1_hits = score_methods(recs["v1_combined"], seed_ids, judgments, hit_at_k, 10, 2)
    print()
    print("v1_combined vs each method (wins, ties, losses)")
    for method in recs:
        if method == "v1_combined":
            continue
        other_hits = score_methods(recs[method], seed_ids, judgments, hit_at_k, 10, 2)
        print("  ", method, win_tie_loss(v1_hits, other_hits))

    # chart: strict hit rate by method, with standard error bars
    rows = []
    for method in recs:
        hits = score_methods(recs[method], seed_ids, judgments, hit_at_k, 10, 2)
        for seed, value in zip(seed_ids, hits):
            rows.append({"method": method, "seed": seed, "hit": value})
    long_df = pd.DataFrame(rows)

    ax = sns.barplot(data=long_df, x="method", y="hit", errorbar="se")
    ax.figure.savefig(eval_dir / ("hit_rate_" + group + ".png"), bbox_inches="tight")
    names = seed_names(eval_dir / "judgments.csv")
    table = per_seed_table(recs, seed_ids, judgments,
                           ["v1_combined", "tags_only", "popularity"], names)
    print()
    print("per seed")
    print(table.to_string(index=False))


if __name__ == "__main__":
    group = "dev"
    if len(sys.argv) > 1:
        group = sys.argv[1]

    if group not in ("dev", "test"):
        raise ValueError("group must be dev or test")
    if group == "test" and "--final" not in sys.argv:
        raise ValueError("test seeds are run once, at the very end: add --final")

    try:
        run_report(group)
    except KeyError as error:
        print("Missing grade for (seed, game):", error)