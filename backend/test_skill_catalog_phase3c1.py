"""
Phase 3C.1 skill catalog: new skills, categories, mention details (match
type, version, ambiguity) and directional relationships.
"""

import pytest

from evaluation import phase3c1
from services.skill_catalog import (
    CATEGORIES, CATEGORY, CONTEXT_ONLY, RELATED, SKILLS, SUPPORTS, canonical_skill, catalog, detect_skills,
    skill_key, skill_mentions, skill_relation,
)


def names(text):
    return set(detect_skills(text))


# ---------------------------------------------------------------- shape

def test_every_skill_has_exactly_one_category():
    listed = [name for members in CATEGORIES.values() for name in members]
    assert len(listed) == len(set(listed)) == len(SKILLS)
    assert set(CATEGORY) == set(SKILLS)
    assert all(item["category"] == CATEGORY[item["name"]] for item in catalog())


def test_no_spelling_belongs_to_two_skills():
    owner = {}
    for name, (aliases, _) in SKILLS.items():
        for spelling in (name,) + tuple(aliases):
            key = skill_key(spelling)
            assert owner.setdefault(key, name) == name, f"{spelling} is both {owner[key]} and {name}"


def test_relationships_only_name_catalog_skills_and_never_point_back():
    for name, targets in SUPPORTS.items():
        assert name in SKILLS and set(targets) <= set(SKILLS)
        for target in targets:
            assert name not in SUPPORTS.get(target, ()), f"{name} <-> {target}"
    assert all(family <= set(SKILLS) for family in RELATED)


@pytest.mark.parametrize("text, skill", [
    ("Experience with Bootstrap and Svelte.", "Bootstrap"),
    ("Experience with Bootstrap and Svelte.", "Svelte"),
    ("APIs in ASP.NET Core.", "ASP.NET"),
    ("Services on .NET 8.", ".NET"),
    ("Experience with Oracle and PostgreSQL.", "Oracle Database"),
    ("MSSQL administration.", "SQL Server"),
    ("Amazon DynamoDB tables.", "DynamoDB"),
    ("Apache Cassandra clusters.", "Cassandra"),
    ("Streaming with Apache Kafka.", "Kafka"),
    ("DAGs in Apache Airflow.", "Airflow"),
    ("Models in dbt.", "dbt"),
    ("Experience with Snowflake.", "Snowflake"),
    ("Notebooks on Databricks.", "Databricks"),
    ("Queries in BigQuery.", "BigQuery"),
    ("Build ETL jobs.", "ETL"),
    ("Monitor data pipelines.", "Data Pipelines"),
    ("Statistics with SciPy and Seaborn.", "Seaborn"),
    ("Train neural networks.", "Neural Networks"),
    ("Store embeddings in a vector database.", "Vector Databases"),
    ("Own model evaluation.", "Model Evaluation"),
    ("Pipelines in Jenkins.", "Jenkins"),
    ("Tune SIEM rules in Splunk.", "SIEM"),
    ("Packet captures in Wireshark.", "Wireshark"),
    ("Identity and access management (IAM).", "Identity and Access Management"),
    ("Lead incident response.", "Incident Response"),
    ("Salesforce CRM administration.", "Salesforce"),
    ("SAP S/4HANA reporting.", "SAP"),
    ("Tickets in ServiceNow.", "ServiceNow"),
    ("Pages in Confluence.", "Confluence"),
    ("Office 365 and G Suite.", "Microsoft 365"),
    ("Office 365 and G Suite.", "Google Workspace"),
    ("Excellent communication skills.", "Communication"),
    ("Project management experience.", "Project Management"),
    ("Routes in Express.", "Express.js"),
    ("Experience with NoSQL stores.", "NoSQL"),
])
def test_new_skills_are_recognised(text, skill):
    assert skill in names(text)


# ---------------------------------------------------------------- pairs from the brief

@pytest.mark.parametrize("text, present, absent", [
    ("We need a JavaScript developer.", {"JavaScript"}, {"Java"}),
    ("Ship React Native apps.", {"React Native"}, {"React"}),
    ("Experience with NoSQL databases.", {"NoSQL"}, {"SQL"}),
    ("Write C# services.", {"C#"}, {"C", "C++"}),
    ("C and C++ for firmware.", {"C", "C++"}, {"C#"}),
    ("Pipelines in GitHub Actions.", {"GitHub Actions"}, {"GitHub"}),
    ("Go to the second floor.", set(), {"Go"}),
    ("Our R&D team reviews proposals.", set(), {"R"}),
    ("Offices across the Rust Belt.", set(), {"Rust"}),
    ("Excel at teamwork and deadlines.", set(), {"Excel"}),
    ("Spark curiosity in young learners.", set(), {"Spark"}),
    ("Improve test coverage and storage.", set(), {"RAG"}),
    ("Build ASP.NET pages.", {"ASP.NET"}, {".NET"}),
    ("Each node in the graph stores a weight.", set(), {"Node.js"}),
    ("Backend in Node.js.", {"Node.js"}, set()),
    ("Our CFO previously worked at Oracle.", set(), {"Oracle Database"}),
    ("Mr. Jenkins will meet you.", set(), {"Jenkins"}),
    ("Please express interest by Friday.", set(), {"Express.js"}),
    ("Snowflake-shaped decorations.", set(), {"Snowflake"}),
    ("Maple sap collection.", set(), {"SAP"}),
    ("A confluence of factors.", set(), {"Confluence"}),
    ("Pandas at the zoo need care.", set(), {"Pandas"}),
    ("Improve airflow in the server room.", set(), {"Airflow"}),
])
def test_look_alike_words_are_told_apart(text, present, absent):
    found = names(text)
    assert present <= found
    assert not (absent & found)


def test_short_skill_names_still_count_in_a_skill_context():
    assert {"R", "Python"} <= names("Statistical analysis in R and Python.")
    assert "Go" in names("Experience with Golang microservices.")
    assert "Excel" in names("Dashboards in Tableau and Excel.")
    assert "Spark" in names("Spark is a plus.")


# ---------------------------------------------------------------- mention details

def _mention(text, skill):
    return next(m for m in skill_mentions(text) if m["skill"] == skill)


def test_mentions_carry_offsets_match_type_and_version():
    text = "Python 3.11, Postgres 15 and C++17; HTML5 pages."
    python = _mention(text, "Python")
    assert text[python["start"]:python["end"]] == "Python"
    assert (python["match"], python["version"]) == ("exact", "3.11")
    postgres = _mention(text, "PostgreSQL")
    assert (postgres["text"], postgres["match"], postgres["version"]) == ("Postgres", "alias", "15")
    assert _mention(text, "C++")["version"] == "17"
    assert _mention(text, "HTML")["version"] == "5"


@pytest.mark.parametrize("text", [
    "3+ years of Python.", "Python 3-5 years.", "Java 8+ preferred.", "Python, 2 years minimum.",
])
def test_years_and_ranges_are_not_versions(text):
    assert all(m["version"] is None for m in skill_mentions(text))


def test_a_bare_context_only_name_is_reported_as_ambiguous_not_counted():
    found = skill_mentions("Go is important to us.")
    assert [(m["skill"], m["ambiguous"]) for m in found] == [("Go", True)]
    assert "Go" not in names("Go is important to us.")
    # Lower case is just a word, not even ambiguous.
    assert skill_mentions("Let's go over the plan.") == []


def test_longest_match_reports_one_mention():
    found = skill_mentions("Microsoft SQL Server and Oracle DB.")
    assert [(m["skill"], m["text"]) for m in found] == [
        ("SQL Server", "Microsoft SQL Server"), ("Oracle Database", "Oracle DB"),
    ]


# ---------------------------------------------------------------- relationships

@pytest.mark.parametrize("have, need, relation", [
    ("PostgreSQL", "SQL", "supports"),
    ("SQL", "PostgreSQL", "related"),
    ("PostgreSQL", "Relational Databases", "supports"),
    ("postgres", "PostgreSQL", "same"),
    ("Next.js", "React", "supports"),
    ("React", "Next.js", "related"),
    ("Spring Boot", "Java", "supports"),
    ("PyTorch", "Machine Learning", "supports"),
    ("MySQL", "PostgreSQL", "related"),
    ("AWS", "Azure", "related"),
    ("Python", "Excel", None),
    ("Docker", "Kubernetes", "related"),
])
def test_relationships_are_directional(have, need, relation):
    assert skill_relation(have, need) == relation


def test_user_defined_skills_are_kept_as_written():
    assert canonical_skill("  Quantum   basket weaving ") == "Quantum basket weaving"
    assert skill_relation("Quantum basket weaving", "Python") is None


def test_context_only_names_are_catalog_spellings():
    spellings = {spelling for name, (aliases, _) in SKILLS.items() for spelling in (name,) + tuple(aliases)}
    assert CONTEXT_ONLY <= spellings


def test_development_skill_cases_are_all_handled():
    result = phase3c1.evaluate_skill_cases("dev")
    assert all(not kind["errors"] for kind in result.values()), [kind["errors"] for kind in result.values()]
