"""Stage F: evaluate recommendations."""
import json
from pathlib import Path
from collections import Counter

file_dir = Path(__file__).resolve().parents[3]
seed_path = file_dir / 'eval' 

def hit_at_k(grades, k:int = 10, threshold=2):
    top_k = grades[:k]

    for grade in top_k:
        if grade >= threshold:
            return 1
    
    return 0

def reciprocal_rank(grades, k:int = 10, threshold=2):
    top_k = grades[:k]

    for grade in top_k:
        for position, grade in enumerate(top_k, start=1):
            if grade >= threshold:
                return 1 / position
       
    return 0

def precision_at_k(grades, k:int=10, threshold=2):
    top_k = grades[:k]
    counts = 0

    for grade in top_k:
        if grade >= threshold:
            counts += 1

    return counts / k

if __name__ == "__main__":
    grades = [0,0,2,0,1,0,0,0,0,0]
    print(hit_at_k(grades), reciprocal_rank(grades), precision_at_k(grades))

