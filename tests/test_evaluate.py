"""Tests for Stage F: ranking metrics, judgment loading, and per-seed scoring.

Everything uses hand-made grade lists or CSVs under tmp_path; the real eval/ folder is never read.
"""
import pytest

from gamefeel.evaluation import evaluate

FIRST_HIT_AT_3 = [0, 0, 2, 0, 1, 0, 0, 0, 0, 0]
ALL_ZERO = [0] * 10
FIRST_HIT_AT_2 = [0, 2, 0, 0, 0, 0, 0, 0, 0, 0]
FIRST_HIT_AT_1 = [2, 0, 0, 0, 0, 0, 0, 0, 0, 0]

CSV_HEADER = "seed_id,seed_name,game_id,game_name,url,grade\n"


# ---------- metrics ----------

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


# ---------- load_judgments ----------

def _write_csv(path, rows, encoding="utf-8"):
    path.write_text(CSV_HEADER + "".join(rows), encoding=encoding)
    return path


# grades 2, 0, x, X, blank, and " 1 " with spaces
@pytest.fixture
def judgments_csv(tmp_path):
    rows = [
        "100,Seed A,201,Game Two,https://example.com/201,2\n",
        "100,Seed A,202,Game Zero,https://example.com/202,0\n",
        "100,Seed A,203,Game Lower X,https://example.com/203,x\n",
        "100,Seed A,204,Game Upper X,https://example.com/204,X\n",
        "100,Seed A,205,Game Blank,https://example.com/205,\n",
        "100,Seed A,206,Game Spaced,https://example.com/206, 1 \n",
    ]
    return _write_csv(tmp_path / "judgments.csv", rows)


def test_load_judgments_keys_are_int_tuples(judgments_csv):
    judgments = evaluate.load_judgments(judgments_csv)
    for key in judgments:
        assert isinstance(key, tuple) and len(key) == 2
        assert all(type(part) is int for part in key)


def test_load_judgments_values_are_ints(judgments_csv):
    judgments = evaluate.load_judgments(judgments_csv)
    assert all(type(value) is int for value in judgments.values())


def test_load_judgments_parses_each_grade(judgments_csv):
    judgments = evaluate.load_judgments(judgments_csv)
    assert judgments[(100, 201)] == 2
    assert judgments[(100, 202)] == 0
    assert judgments[(100, 203)] == 0  # x
    assert judgments[(100, 204)] == 0  # X
    assert judgments[(100, 206)] == 1  # " 1 " with surrounding spaces


def test_load_judgments_skips_blank_grade(judgments_csv):
    judgments = evaluate.load_judgments(judgments_csv)
    assert (100, 205) not in judgments
    assert len(judgments) == 5


# a file saved with a UTF-8 BOM (as Excel does) and a ™ in a game name still loads
def test_load_judgments_bom_and_trademark(tmp_path):
    rows = [
        "100,Seed A,301,Some Game™,https://example.com/301,2\n",
        "100,Seed A,302,Other Game,https://example.com/302,x\n",
    ]
    path = _write_csv(tmp_path / "bom.csv", rows, encoding="utf-8-sig")
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # the BOM is really there

    judgments = evaluate.load_judgments(path)
    assert judgments == {(100, 301): 2, (100, 302): 0}


# ---------- grades_for ----------

def test_grades_for_follows_ranked_order():
    judgments = {(1, 10): 2, (1, 20): 1, (1, 30): 0}
    assert evaluate.grades_for([30, 10, 20], 1, judgments) == [0, 2, 1]
    assert evaluate.grades_for([10, 20, 30], 1, judgments) == [2, 1, 0]


def test_grades_for_missing_pair_raises():
    judgments = {(1, 10): 2, (1, 20): 1}
    with pytest.raises(KeyError):
        evaluate.grades_for([10, 20, 99], 1, judgments)


# ---------- score_methods ----------

# worked example: seeds A, B, C, D with 10 recommendations each
WORKED_GRADES = {
    1: [0, 0, 2, 0, 1, 0, 0, 0, 0, 0],  # A
    2: [0] * 10,                         # B
    3: [0, 2, 0, 0, 0, 0, 0, 0, 0, 0],  # C
    4: [2, 0, 0, 0, 0, 0, 0, 0, 0, 0],  # D
}


def _fake_inputs(grades_by_seed):
    """Build recs (string seed keys, like the JSON) and a judgments dict from grade lists."""
    recs = {}
    judgments = {}
    for seed, grades in grades_by_seed.items():
        game_ids = [seed * 1000 + i for i in range(len(grades))]
        recs[str(seed)] = game_ids
        for game_id, grade in zip(game_ids, grades):
            judgments[(seed, game_id)] = grade
    return recs, judgments


@pytest.fixture
def worked():
    recs, judgments = _fake_inputs(WORKED_GRADES)
    return recs, [1, 2, 3, 4], judgments


def test_score_methods_hit_at_k(worked):
    recs, seeds, judgments = worked
    scores = evaluate.score_methods(recs, seeds, judgments, evaluate.hit_at_k, 10, 2)
    assert scores == [1, 0, 1, 1]
    assert sum(scores) / len(scores) == pytest.approx(0.75)


def test_score_methods_reciprocal_rank(worked):
    recs, seeds, judgments = worked
    scores = evaluate.score_methods(recs, seeds, judgments, evaluate.reciprocal_rank, 10, 2)
    assert scores == pytest.approx([1 / 3, 0, 0.5, 1])
    assert round(sum(scores) / len(scores), 3) == 0.458


def test_score_methods_precision_at_k(worked):
    recs, seeds, judgments = worked
    scores = evaluate.score_methods(recs, seeds, judgments, evaluate.precision_at_k, 10, 2)
    assert scores == pytest.approx([0.1, 0, 0.1, 0.1])


# a seed whose best grade is 1 is a miss at threshold 2 and a hit at threshold 1
def test_score_methods_threshold_one_changes_result():
    grades_by_seed = dict(WORKED_GRADES)
    grades_by_seed[5] = [0, 0, 1, 0, 0, 0, 0, 0, 0, 0]  # E: best grade is 1
    recs, judgments = _fake_inputs(grades_by_seed)

    strict = evaluate.score_methods(recs, [5], judgments, evaluate.hit_at_k, 10, 2)
    loose = evaluate.score_methods(recs, [5], judgments, evaluate.hit_at_k, 10, 1)
    assert strict == [0]
    assert loose == [1]

    rr_strict = evaluate.score_methods(recs, [5], judgments, evaluate.reciprocal_rank, 10, 2)
    rr_loose = evaluate.score_methods(recs, [5], judgments, evaluate.reciprocal_rank, 10, 1)
    assert rr_strict == [0]
    assert rr_loose == pytest.approx([1 / 3])
