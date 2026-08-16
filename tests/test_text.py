from app.text import (
    bridge_terms,
    contains_deletion_marker,
    contains_update_marker,
    coverage_score,
    entity_phrases,
    exact_anchor_score,
    fts_query,
    fts_group_query,
    informative_terms,
    is_trajectory_query,
    normalized_temporal_millis,
    procedure_step_number,
    question_attribute_terms,
    lexical_terms,
    retrieval_terms,
    semantic_terms,
    sensitive_categories,
    temporal_intent,
)


def test_cjk_terms_are_segmented() -> None:
    terms = lexical_terms("我喜欢茉莉花茶")
    assert "茉莉" in terms
    assert "花茶" in terms


def test_fts_query_quotes_terms() -> None:
    assert fts_query(["jasmine", "tea"]) == '"jasmine" OR "tea"'
    assert fts_group_query([["jasmine", "tea"], ["latest"]]) == (
        '("jasmine" OR "tea") AND ("latest")'
    )


def test_coverage_score_detects_overlap() -> None:
    assert coverage_score({"jasmine", "tea"}, "jasmine tea is preferred") == 1.0


def test_informative_terms_remove_question_scaffolding() -> None:
    terms = informative_terms("What is my current favorite drink?")
    assert "what" not in terms
    assert {"current", "favorite", "drink"} <= set(terms)


def test_temporal_intent_distinguishes_latest_and_earliest() -> None:
    assert temporal_intent("What is the latest preference?") == "latest"
    assert temporal_intent("What was the first preference?") == "earliest"
    assert temporal_intent("What happened after the move?") == "sequence"
    assert temporal_intent("What happened in the blast radius?") == "none"


def test_exact_anchors_and_update_markers() -> None:
    assert exact_anchor_score("Did it happen in 2024?", "The event happened in 2024.") > 0
    assert contains_update_marker("Actually, I changed it to jasmine tea.")
    assert contains_deletion_marker("Please forget my old address.")
    assert not contains_deletion_marker("I forgot where the station is.")


def test_retrieval_terms_tolerate_typos_and_compounds() -> None:
    assert set(retrieval_terms("bookshelf")) & set(retrieval_terms("books"))
    assert set(retrieval_terms("persue")) & set(retrieval_terms("pursue"))


def test_semantic_terms_expand_general_memory_concepts() -> None:
    terms = set(semantic_terms("What career did I choose after university?"))
    assert {"profession", "education", "degree"} <= terms


def test_bridge_terms_extract_new_entity_without_reusing_query_entity() -> None:
    terms = bridge_terms(["Alice's mentor is Bob."], excluded={"alice", "mentor"})
    assert "bob" in terms
    assert "alice" not in terms


def test_question_attribute_terms_are_conservative() -> None:
    assert question_attribute_terms("What is Project Mercury's launch date?") == {"date"}
    assert question_attribute_terms("What is my recovery email? Return only evidence.") == {"email"}
    assert question_attribute_terms("What happened after the office move?") == set()
    assert question_attribute_terms("How did my plan change over time?") == set()


def test_calendar_references_normalize_without_guessing() -> None:
    assert normalized_temporal_millis("Effective March 1, 2024") == 1709251200000
    assert normalized_temporal_millis("as of April 2024") == 1711929600000
    assert normalized_temporal_millis("on 2024-06-15") == 1718409600000
    assert normalized_temporal_millis("sometime soon") is None


def test_trajectory_queries_include_change_over_time() -> None:
    assert is_trajectory_query("What happened in sequence?")
    assert is_trajectory_query("How did my plan change over time?")
    assert not is_trajectory_query("What is my current plan?")


def test_entity_phrases_preserve_explicit_multiword_edges() -> None:
    assert entity_phrases("Where did Alice's mentor relocate?") == {"alice"}
    assert entity_phrases("Alice's mentor is Bob Chen.") == {"alice", "bob chen"}
    assert entity_phrases("Bob Chen works for Acme Robotics.") == {
        "bob chen", "acme robotics",
    }


def test_procedure_step_number_is_explicit_only() -> None:
    assert procedure_step_number("Orion deployment step 3: restore writes.") == 3
    assert procedure_step_number("The second phase validates health.") == 2
    assert procedure_step_number("Run the migration later.") is None


def test_sensitive_categories_ignore_generic_privacy_language() -> None:
    assert sensitive_categories("Return a privacy-safe answer") == set()
    assert sensitive_categories("What is my private account password?") == {"password"}
    assert sensitive_categories("My recovery code is ORBIT-8821") == {"recovery_code"}
