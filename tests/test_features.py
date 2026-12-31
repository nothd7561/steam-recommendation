"""Tests for Stage D feature building."""
import pandas as pd
import pytest

from gamefeel.model import features


# --- weights ---------------------------------------------------------------
def test_weights_binary():
    # binary mode turns any positive vote count into 1
    assert features.weights(249, "binary") == 1


def test_weights_raw():
    # raw mode returns the vote count unchanged
    assert features.weights(249, "raw") == 249


def test_weights_sqrt():
    # sqrt mode shrinks big counts more than small ones
    assert features.weights(249, "sqrt") == pytest.approx(15.78, abs=0.01)
    assert features.weights(39, "sqrt") == pytest.approx(6.24, abs=0.01)


def test_weights_unknown_mode_raises():
    # an unknown mode is an error, not a silent default
    with pytest.raises(ValueError):
        features.weights(249, "log")


# --- build_tag_dicts -------------------------------------------------------
TAG_ROWS = [(1, "cyberpunk", 220), (1, "cartoon", 190), (2, "cyberpunk", 66)]


def test_build_tag_dicts_binary():
    # binary mode gives every tag a weight of 1, grouped by game
    result = features.build_tag_dicts(TAG_ROWS, "binary")
    assert result == {1: {"cyberpunk": 1, "cartoon": 1}, 2: {"cyberpunk": 1}}


def test_build_tag_dicts_raw():
    # raw mode keeps the vote counts as weights
    result = features.build_tag_dicts(TAG_ROWS, "raw")
    assert result == {1: {"cyberpunk": 220, "cartoon": 190}, 2: {"cyberpunk": 66}}


# --- build_attribute_dicts -------------------------------------------------
def test_build_attribute_dicts_filters_categories():
    # genres are prefixed and lowercased; only kept categories survive (Steam Cloud is dropped)
    genre_rows = [(1, "Action"), (1, "Adventure"), (2, "Action")]
    category_rows = [(1, "Single-player"), (1, "Steam Cloud"), (2, "Steam Cloud")]
    result = features.build_attribute_dicts(genre_rows, category_rows)
    assert result == {
        1: {"genre:action": 1, "genre:adventure": 1, "category:single-player": 1},
        2: {"genre:action": 1},
    }


# --- build_tag_matrix ------------------------------------------------------
DF = pd.DataFrame(index=[1, 2, 3])
TAG_DICT = {1: {"cyberpunk": 1, "cartoon": 1}, 2: {"cyberpunk": 1, "rhythm": 1}}


def test_build_tag_matrix_shape():
    # one row per game in df, one column per distinct tag
    _, _, matrix = features.build_tag_matrix(DF, TAG_DICT)
    assert matrix.shape == (3, 3)


def test_build_tag_matrix_untagged_game_is_zero_row():
    # game 3 has no tags, so its row has no nonzero entries
    _, _, matrix = features.build_tag_matrix(DF, TAG_DICT)
    assert list(matrix.getnnz(axis=1)) == [2, 2, 0]


def test_build_tag_matrix_rows_dot_is_cosine():
    # rows are L2-normalized, so the dot product of two rows is their cosine similarity
    _, _, matrix = features.build_tag_matrix(DF, TAG_DICT)
    dot = matrix[0].multiply(matrix[1]).sum()
    assert dot == pytest.approx(0.3665, abs=0.001)
