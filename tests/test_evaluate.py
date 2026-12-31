"""Tests for Stage F ranking metrics, on hand-made grade lists."""
import pytest

from gamefeel.evaluation import evaluate

FIRST_HIT_AT_3 = [0, 0, 2, 0, 1, 0, 0, 0, 0, 0]
ALL_ZERO = [0] * 10
FIRST_HIT_AT_2 = [0, 2, 0, 0, 0, 0, 0, 0, 0, 0]
FIRST_HIT_AT_1 = [2, 0, 0, 0, 0, 0, 0, 0, 0, 0]


# first relevant item at rank 3: hit 1, RR 1/3, precision 1/10 (the grade-1 item is below threshold)
def test_first_hit_at_rank_3():
    assert evaluate.hit_at_k(FIRST_HIT_AT_3) == 1
    assert evaluate.reciprocal_rank(FIRST_HIT_AT_3) == pytest.approx(1 / 3)
    assert evaluate.precision_at_k(FIRST_HIT_AT_3) == pytest.approx(0.1)


# nothing relevant: every metric is 0
def test_all_zero_grades():
    assert evaluate.hit_at_k(ALL_ZERO) == 0
    assert evaluate.reciprocal_rank(ALL_ZERO) == 0
    assert evaluate.precision_at_k(ALL_ZERO) == 0


# first relevant item at rank 2: RR is 1/2
def test_first_hit_at_rank_2():
    assert evaluate.hit_at_k(FIRST_HIT_AT_2) == 1
    assert evaluate.reciprocal_rank(FIRST_HIT_AT_2) == pytest.approx(0.5)
    assert evaluate.precision_at_k(FIRST_HIT_AT_2) == pytest.approx(0.1)


# first relevant item at rank 1: RR is 1
def test_first_hit_at_rank_1():
    assert evaluate.hit_at_k(FIRST_HIT_AT_1) == 1
    assert evaluate.reciprocal_rank(FIRST_HIT_AT_1) == pytest.approx(1.0)
    assert evaluate.precision_at_k(FIRST_HIT_AT_1) == pytest.approx(0.1)


# the threshold decides which grade counts as relevant: rank 4 at threshold 2, rank 2 at threshold 1
def test_reciprocal_rank_depends_on_threshold():
    grades = [0, 1, 0, 2]
    assert evaluate.reciprocal_rank(grades, threshold=2) == pytest.approx(0.25)
    assert evaluate.reciprocal_rank(grades, threshold=1) == pytest.approx(0.5)


# a list shorter than k still divides by k, so 1 relevant out of 3 items is 1/10 not 1/3
def test_precision_short_list_divides_by_k():
    assert evaluate.precision_at_k([2, 0, 0], k=10) == pytest.approx(0.1)


# an empty list returns 0 for all three metrics
def test_empty_list_returns_zero():
    assert evaluate.hit_at_k([]) == 0
    assert evaluate.reciprocal_rank([]) == 0
    assert evaluate.precision_at_k([]) == 0
