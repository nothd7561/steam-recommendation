"""Tests for Stage E similarity functions, on tiny hand-built inputs."""
import subprocess
import sys
import textwrap
import warnings
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from gamefeel.model import similarity

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# --- block_similarity ------------------------------------------------------

# identical rows score 1.0, rows with no shared columns score 0.0
def test_block_similarity_known_values():
    sim = similarity.block_similarity(csr_matrix([[1, 0], [1, 0], [0, 1]]))
    assert sim.shape == (3, 3)
    assert sim[0][1] == pytest.approx(1.0)
    assert sim[0][2] == 0.0


# every row with data is perfectly similar to itself
def test_block_similarity_diagonal_is_one():
    sim = similarity.block_similarity(csr_matrix([[1, 2], [3, 1], [0, 1]]))
    assert np.allclose(np.diag(sim), 1.0)


# an all-zero row gives 0.0 everywhere in its row, even on the diagonal
def test_block_similarity_zero_row_is_all_zero():
    sim = similarity.block_similarity(csr_matrix([[1, 0], [0, 0], [0, 1]]))
    assert np.all(sim[1] == 0.0)
    assert sim[1][1] == 0.0


# sim[i][j] equals sim[j][i]
def test_block_similarity_is_symmetric():
    sim = similarity.block_similarity(csr_matrix([[1, 2], [3, 1], [0, 1]]))
    assert np.allclose(sim, sim.T)


# --- block_has_data --------------------------------------------------------

# a zero row in the middle is the only False
def test_block_has_data_finds_zero_row():
    mask = similarity.block_has_data(csr_matrix([[1, 0], [0, 1], [0, 0], [1, 1]]))
    assert list(mask) == [True, True, False, True]


# output is a numpy bool array with one value per row
def test_block_has_data_returns_bool_array_per_row():
    mask = similarity.block_has_data(csr_matrix([[1, 0], [0, 1], [0, 0], [1, 1]]))
    assert isinstance(mask, np.ndarray)
    assert mask.dtype == bool
    assert len(mask) == 4


# --- pair_mask -------------------------------------------------------------

# True only where both games have data
def test_pair_mask_true_only_for_pairs_with_data():
    mask = similarity.pair_mask(np.array([True, False, True]))
    expected = np.array([[True, False, True],
                         [False, False, False],
                         [True, False, True]])
    assert np.array_equal(mask, expected)


# the game without data is False across its whole row and column
def test_pair_mask_missing_game_row_and_column_false():
    mask = similarity.pair_mask(np.array([True, False, True]))
    assert not mask[1, :].any()
    assert not mask[:, 1].any()


# mask[i][j] equals mask[j][i]
def test_pair_mask_is_symmetric():
    mask = similarity.pair_mask(np.array([True, False, True]))
    assert np.array_equal(mask, mask.T)


# --- combine ---------------------------------------------------------------

def make_sims():
    return {"text": np.full((2, 2), 0.2), "attrs": np.full((2, 2), 0.6)}


def make_masks():
    return {"text": np.ones((2, 2), dtype=bool), "attrs": np.ones((2, 2), dtype=bool)}


# equal weights average 0.2 and 0.6 to 0.4 in every cell
def test_combine_equal_weights():
    result = similarity.combine(make_sims(), make_masks(), {"text": 1, "attrs": 1})
    assert np.allclose(result, 0.4)


# weights 1 and 3 give (1*0.2 + 3*0.6) / 4 = 0.5
def test_combine_unequal_weights():
    result = similarity.combine(make_sims(), make_masks(), {"text": 1, "attrs": 3})
    assert np.allclose(result, 0.5)


# a masked-out block is left out of that cell, so only text counts there
def test_combine_masked_block_uses_text_alone():
    masks = make_masks()
    masks["attrs"][0, 1] = False
    result = similarity.combine(make_sims(), masks, {"text": 1, "attrs": 1})
    assert result[0, 1] == pytest.approx(0.2)


# a cell with every block masked out is NaN, with no divide-by-zero warning
def test_combine_all_masked_cell_is_nan_without_warning():
    masks = make_masks()
    masks["text"][0, 1] = False
    masks["attrs"][0, 1] = False
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # any warning fails the test
        result = similarity.combine(make_sims(), masks, {"text": 1, "attrs": 1})
    assert np.isnan(result[0, 1])


# combine does not change the arrays passed in
def test_combine_does_not_mutate_inputs():
    sims, masks = make_sims(), make_masks()
    masks["attrs"][0, 1] = False
    sims_before = {k: v.copy() for k, v in sims.items()}
    masks_before = {k: v.copy() for k, v in masks.items()}
    similarity.combine(sims, masks, {"text": 1, "attrs": 1})
    for k in sims:
        assert np.array_equal(sims[k], sims_before[k])
        assert np.array_equal(masks[k], masks_before[k])


# --- top_k -----------------------------------------------------------------

IDS = [111, 222, 333]
COMBINED = np.array([[1.0, 0.3, 0.7],
                     [0.3, 1.0, 0.5],
                     [0.7, 0.5, 1.0]])


# best match first, and the seed itself is excluded even though its score is highest
def test_top_k_best_first_excludes_seed():
    assert similarity.top_k(COMBINED, IDS, 111, 5) == [(333, 0.7), (222, 0.3)]


# k smaller than the number of matches truncates the list
def test_top_k_truncates_to_k():
    assert similarity.top_k(COMBINED, IDS, 111, 1) == [(333, 0.7)]


# NaN scores are skipped, never returned
def test_top_k_skips_nan():
    combined = COMBINED.copy()
    combined[0, 2] = np.nan
    assert similarity.top_k(combined, IDS, 111, 5) == [(222, 0.3)]


# a seed id that isn't in app_ids raises ValueError
def test_top_k_unknown_seed_raises():
    with pytest.raises(ValueError):
        similarity.top_k(COMBINED, IDS, 999, 3)


# --- import safety ---------------------------------------------------------

# importing gamefeel.model.similarity must not open anything under data/ or connect to SQLite
def test_import_does_not_touch_data_files():
    # runs the import in a fresh Python process with an audit hook; Python itself
    # reports every open() and sqlite3.connect, so nothing is mocked
    code = textwrap.dedent("""
        import os, sys
        data_dir = os.path.normcase(os.path.abspath(sys.argv[1]))
        touched = []
        def hook(event, args):
            if event == "sqlite3.connect":
                touched.append("sqlite3.connect " + str(args[0]))
            elif event == "open" and args and isinstance(args[0], (str, os.PathLike)):
                path = os.path.normcase(os.path.abspath(str(args[0])))
                if path.startswith(data_dir):
                    touched.append("open " + str(args[0]))
        sys.addaudithook(hook)
        import gamefeel.model.similarity
        print(touched)
    """)
    result = subprocess.run(
        [sys.executable, "-c", code, str(PROJECT_ROOT / "data")],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]", "import touched: " + result.stdout.strip()
