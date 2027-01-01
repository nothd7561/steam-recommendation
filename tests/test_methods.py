"""Tests for the weight-variant methods in Stage F4, on small made-up feature blocks.

No real data: the features and the games table are built in memory.
"""
import numpy as np
import pandas as pd
import pytest
from scipy.sparse import csr_matrix

from gamefeel.evaluation import methods

VARIANTS = ["v1_tags_heavy", "v1_no_attrs"]
N_GAMES = 12
K = 5


def make_inputs():
    """12 fake games with text, tags and attrs blocks; a few rows are empty to exercise the masks."""
    rng = np.random.default_rng(0)
    app_ids = [1000 + i for i in range(N_GAMES)]

    blocks = {}
    for name, n_cols in [("text", 8), ("tags", 6), ("attrs", 4)]:
        dense = rng.random((N_GAMES, n_cols))
        dense[dense < 0.5] = 0  # make it sparse-ish
        blocks[name] = dense
    blocks["tags"][3] = 0  # game 1003 has no tags
    blocks["attrs"][7] = 0  # game 1007 has no attrs

    features = {"app_ids": app_ids}
    for name in blocks:
        features[name] = csr_matrix(blocks[name])

    df = pd.DataFrame({"n_reviews": rng.integers(1, 1000, N_GAMES)}, index=app_ids)
    return df, features, app_ids


@pytest.fixture
def recs():
    df, features, app_ids = make_inputs()
    return methods.build_recommendations(df, features, app_ids, k=K), app_ids


# both variants exist and have a list for every seed
def test_variants_present_for_every_seed(recs):
    result, seed_ids = recs
    for name in VARIANTS:
        assert name in result
        assert set(result[name]) == {str(seed) for seed in seed_ids}


# no variant ever recommends the seed to itself
def test_variants_exclude_seed(recs):
    result, seed_ids = recs
    for name in VARIANTS:
        for seed in seed_ids:
            assert seed not in result[name][str(seed)]


# lists are full length here, and hold no duplicates
def test_variants_list_length_and_unique(recs):
    result, seed_ids = recs
    for name in VARIANTS:
        for seed in seed_ids:
            ranked = result[name][str(seed)]
            assert len(ranked) == K
            assert len(set(ranked)) == len(ranked)


# two runs on the same input give the same lists
def test_variants_deterministic():
    df, features, app_ids = make_inputs()
    first = methods.build_recommendations(df, features, app_ids, k=K)
    df, features, app_ids = make_inputs()
    second = methods.build_recommendations(df, features, app_ids, k=K)
    for name in VARIANTS:
        assert first[name] == second[name]


# each variant matches combine() + top_ids() called directly with its weights
def test_variants_match_combine_with_their_weights(recs):
    result, seed_ids = recs
    _, features, app_ids = make_inputs()
    sims = {}
    masks = {}
    for block in ["text", "tags", "attrs"]:
        sims[block] = methods.block_similarity(features[block])
        masks[block] = methods.pair_mask(methods.block_has_data(features[block]))
    for name in VARIANTS:
        combined = methods.combine(sims, masks, methods.VARIANT_WEIGHTS[name])
        for seed in seed_ids:
            assert result[name][str(seed)] == methods.top_ids(combined, app_ids, seed, K)


# the weights in each variant sum to 1 and cover exactly the three blocks
def test_variant_weights_sum_to_one():
    assert set(methods.VARIANT_WEIGHTS) == set(VARIANTS)
    for name, weights in methods.VARIANT_WEIGHTS.items():
        assert set(weights) == {"text", "tags", "attrs"}
        assert sum(weights.values()) == pytest.approx(1.0)
