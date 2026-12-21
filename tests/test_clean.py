from gamefeel import clean


def test_clean_tags_strips_lowercases_and_merges_synonyms():
    pairs = [("Dystopian ", 215), ("Funny", 221), ("Comedy", 141)]
    assert clean.clean_tags(pairs) == [("dystopian", 215), ("funny", 221)]


def test_clean_tags_collision_takes_max_not_sum():
    pairs = [("Cartoon", 190), ("Cartoony", 140)]
    assert clean.clean_tags(pairs) == [("cartoon", 190)]