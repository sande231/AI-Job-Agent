"""
Phase 3C: skill-name recognition (services/skill_catalog.py).

Short names (C, R, Go) and names that are also ordinary words (Spark,
Excel, Rust, Node) count only in a skill context; a few aliases have their
own case rule. Synthetic text only.
"""

import pytest

from services.skill_catalog import canonical_skill, detect_skills, text_supports_skill


def found(text):
    return set(detect_skills(text))


@pytest.mark.parametrize("text", [
    "Skills: ML, Python",
    "Two years as an ML engineer",
    "Built forecasting models with ML",
])
def test_ml_in_capitals_is_machine_learning(text):
    assert "Machine Learning" in found(text)


@pytest.mark.parametrize("text", ["Add 5 ml of buffer", "ml-based dosing (ml per kg)"])
def test_lower_case_ml_is_not_machine_learning(text):
    assert "Machine Learning" not in found(text)


@pytest.mark.parametrize("text, skill", [
    ("Backend services in golang", "Go"),
    ("Strong Golang skills", "Go"),
    ("Prototyped Gen AI features", "Generative AI"),
    ("familiar with gen ai tools", "Generative AI"),
    ("Built a retrieval-augmented generation demo", "RAG"),
    ("Wrote unit tests for every endpoint", "Unit Testing"),
])
def test_aliases(text, skill):
    assert skill in found(text)


@pytest.mark.parametrize("text, skill", [
    ("Experience with Go and gRPC", "Go"),
    ("Wrote ETL jobs in Go and Python", "Go"),
    ("Statistical analysis in R and Python", "R"),
    ("Nice-to-haves: Python or R for analysis.", "R"),
    ("Languages: C, Python", "C"),
    ("- Go", "Go"),
    ("1. R", "R"),
    ("Required: Linux, Bash, C.", "C"),
    ("Pivot tables in Microsoft Excel", "Excel"),
    ("Advanced Excel (VLOOKUP, pivot tables)", "Excel"),
    ("Excel spreadsheets for the finance team", "Excel"),
    ("Must-haves: SQL, Excel, Tableau.", "Excel"),
    ("Data processing with Apache Spark", "Spark"),
    ("Batch jobs using Spark", "Spark"),
    ("Services written in Rust and C++", "Rust"),
    ("Rust programming for embedded devices", "Rust"),
    ("REST services built with Node and Express", "Node.js"),
    ("Python, Node and Go microservices", "Node.js"),
])
def test_short_and_ordinary_word_names_count_in_a_skill_context(text, skill):
    assert skill in found(text)


@pytest.mark.parametrize("text, skill", [
    ("Go to the office twice a week", "Go"),
    ("Ran our R&D budget meetings", "R"),
    ("Spark curiosity in students through projects", "Spark"),
    ("Excel at teamwork and communication", "Excel"),
    ("Grew up in the Rust Belt", "Rust"),
    ("Rust removal and repainting of steel bridges", "Rust"),
    ("Node in a linked list points to the next item", "Node.js"),
    ("Earned a C in chemistry", "C"),
    ("Plan B, plan C", "C"),
])
def test_ordinary_uses_do_not_count(text, skill):
    assert skill not in found(text)


def test_two_context_only_words_do_not_vouch_for_each_other():
    # "Go" next to "R" is not enough on its own: neither is a sure skill.
    assert not found("Go R") & {"Go", "R"}


def test_existing_false_friends_still_hold():
    assert found("Shipped React Native apps") == {"React Native"}
    assert "Java" not in found("Skills: JavaScript")
    assert "C" not in found("Languages: C++, Python")
    assert "SQL" not in found("Data stored in Postgres")


def test_text_supports_skill_uses_the_same_context_rules():
    assert text_supports_skill("Experience with Go", "golang")
    assert not text_supports_skill("Go to the office", "Go")
    assert text_supports_skill("Skills: ML", "machine learning")
    assert not text_supports_skill("Excel at teamwork", "Excel")


def test_canonical_names_for_the_new_aliases():
    assert canonical_skill("ml") == "Machine Learning"
    assert canonical_skill("gen ai") == "Generative AI"
    assert canonical_skill("unit tests") == "Unit Testing"
