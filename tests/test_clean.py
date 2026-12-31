import pytest

from gamefeel.store import clean


def test_clean_tags_strips_lowercases_and_merges_synonyms():
    pairs = [("Dystopian ", 215), ("Funny", 221), ("Comedy", 141)]
    assert clean.clean_tags(pairs) == [("dystopian", 215), ("funny", 221)]


def test_clean_tags_collision_takes_max_not_sum():
    pairs = [("Cartoon", 190), ("Cartoony", 140)]
    assert clean.clean_tags(pairs) == [("cartoon", 190)]


def test_clean_text_strips_tags_and_decodes_entities():
    raw = 'Amsterdam.<br><br>Red is &quot;lost&quot;'
    assert clean.clean_text(raw) == 'Amsterdam. Red is "lost"'


def test_clean_text_none_returns_empty_string():
    assert clean.clean_text(None) == ""


def test_clean_text_collapses_spaces_and_newlines():
    assert clean.clean_text("  one   two\n\nthree \n") == "one two three"


def test_review_rate_normal_counts():
    assert clean.review_rate(8, 2) == (10, pytest.approx(0.8))


def test_review_rate_zero_reviews_gives_missing_rate_not_zero():
    assert clean.review_rate(0, 0) == (0, None)


def test_review_rate_missing_count_gives_none_none():
    assert clean.review_rate(None, 5) == (None, None)


def test_parse_release_date_store_format_to_iso():
    assert clean.parse_release_date("Aug 18, 2023") == "2023-08-18"


def test_parse_release_date_unparseable_returns_none():
    assert clean.parse_release_date("Coming soon") is None


def test_parse_release_date_empty_string_returns_none():
    assert clean.parse_release_date("") is None