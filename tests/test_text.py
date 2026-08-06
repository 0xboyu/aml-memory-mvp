from app.text import coverage_score, fts_query, lexical_terms


def test_cjk_terms_are_segmented() -> None:
    terms = lexical_terms("我喜欢茉莉花茶")
    assert "茉莉" in terms
    assert "花茶" in terms


def test_fts_query_quotes_terms() -> None:
    assert fts_query(["jasmine", "tea"]) == '"jasmine" OR "tea"'


def test_coverage_score_detects_overlap() -> None:
    assert coverage_score({"jasmine", "tea"}, "jasmine tea is preferred") == 1.0

