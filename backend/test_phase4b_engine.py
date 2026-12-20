"""
Phase 4B: the duplicate engine (normalization, pair classification,
groups). Synthetic postings only; nothing here touches a database, the
network or the AI.
"""

import random

from services.duplicates import classify as c
from services.duplicates import grouping
from services.duplicates import normalize as n
from services.duplicates.text import content_of, similarity

DESCRIPTION = (
    "<p>The Payments team is hiring a Software Engineering Intern to join us in Baltimore, MD.</p>"
    "<p>What you will do:</p><ul><li>Build and test REST APIs in Python.</li><li>Write unit and integration tests."
    "</li><li>Review pull requests with a mentor.</li><li>Improve the performance of database queries.</li>"
    "<li>Add logging and metrics to services.</li></ul><p>What you bring:</p><ul><li>Experience with Python, "
    "Java or Go.</li><li>Familiarity with Git and code review.</li><li>Comfort with SQL.</li></ul>"
    "<p>Example Tech is an equal opportunity employer. All qualified applicants will receive consideration.</p>"
)


def posting(key, **fields):
    record = {"key": key, "kind": "live", "provider": "board_a", "source_type": "aggregator",
              "title": "Software Engineering Intern", "company": "Example Tech", "location": "Baltimore, MD",
              "description": DESCRIPTION, "posted_at": "2026-12-01T08:00:00Z"}
    record.update(fields)
    return record


def classify(a, b, patterns=()):
    pa, pb = c.build_posting(a, patterns), c.build_posting(b, patterns)
    c.finish_posting(pa)
    c.finish_posting(pb)
    return c.classify(pa, pb)


# ---------------------------------------------------------------- normalization

def test_company_normalization_keeps_distinct_employers_apart():
    assert n.employer_key("Example Technologies, Inc.") == n.employer_key("example technologies inc") == \
        n.employer_key("The Example Technologies LLC") == "example technologies"
    assert n.employer_key("Café Lumière Foods") == n.employer_key("CAFE LUMIERE FOODS")
    assert n.employer_key("Smith & Jones") == n.employer_key("Smith and Jones")
    # Similar names stay different employers.
    assert n.employer_relation(n.employer_key("Northwind Health"), n.employer_key("Northwind Health Partners")) == \
        "different"
    assert n.employer_relation("northwind health", "nh") == "initials"
    assert n.employer_relation("summit staffing partners", "northwind health") == "agency"
    # The suffix "Group" is removed only when something remains.
    assert n.employer_key("Group") == "group"


def test_title_normalization_keeps_every_distinguishing_word():
    a = n.title_facts("Sr. Software Eng. - Payments")
    b = n.title_facts("Senior Software Engineer, Payments")
    assert a.core == b.core == "software engineer" and a.levels == b.levels == {"senior"}
    assert a.specialization == b.specialization == {"payments"}
    assert n.title_facts("Software Engineering Intern - Summer 2027").seasons == {"summer"}
    assert n.title_facts("Software Engineering Intern - Summer 2027").years == {"2027"}
    assert n.title_facts("Data Analyst II").level_numbers == {"2"}
    assert n.title_facts("Customer Support Representative (Part-Time)").employment == {"parttime"}
    assert n.title_facts("Software Engineer, New Grad 2026").levels == {"newgrad"}
    assert n.title_facts("Data Analyst (Remote)").arrangement == {"remote"}
    assert n.title_facts("Data Analyst (Remote)").core == "data analyst"
    for first, second in (("Senior Data Analyst", "Junior Data Analyst"), ("Data Analyst", "Data Analyst Intern"),
                          ("Intern - Summer 2027", "Intern - Fall 2027"), ("Analyst I", "Analyst II"),
                          ("New Grad 2026", "New Grad 2027"), ("Engineer - Payments", "Engineer - Search"),
                          ("Store Manager", "Store Associate"), ("Rep (Part-Time)", "Rep (Full-Time)")):
        assert n.title_contradiction(n.title_facts(first), n.title_facts(second)), (first, second)
    assert n.title_contradiction(n.title_facts("Engineer - Payments"), n.title_facts("Engineer")) is None


def test_location_normalization():
    a = n.location_facts("Baltimore, Maryland, United States")
    b = n.location_facts("Hybrid - Baltimore, MD")
    assert a.cities == b.cities == {("baltimore", "md")} and b.arrangement == "hybrid"
    assert n.location_relation(a, b) == "compatible"
    assert n.location_relation(n.location_facts("Remote - US"), n.location_facts("Remote (Canada only)")) == \
        "region_conflict"
    assert n.location_relation(n.location_facts("Towson, MD"), n.location_facts("Columbia, MD")) == "different_cities"
    multi = n.location_facts("Baltimore, MD; Columbia, MD")
    assert multi.multiple and n.location_relation(multi, n.location_facts("Columbia, Maryland")) == "compatible"
    assert n.location_relation(n.location_facts("Remote"), n.location_facts("Baltimore, MD")) == "arrangement_differs"
    assert n.location_facts("").unknown
    assert n.location_relation(n.location_facts(""), a) == "unknown"


def test_link_keys_drop_tracking_only_and_keep_identifiers():
    a = n.link_facts("https://Careers.Example.com:443/jobs/4411/?utm_source=x&gclid=1")
    b = n.link_facts("http://careers.example.com/jobs/4411")
    assert a.key == b.key == "careers.example.com/jobs/4411" and a.job_specific
    # Query parameters and fragments that identify a job are kept.
    assert n.link_facts("https://ats.example.com/view?jobId=101").key != n.link_facts(
        "https://ats.example.com/view?jobId=202").key
    assert n.link_facts("https://ats.example.com/#/job/101").key != n.link_facts("https://ats.example.com/#/job/202").key
    # Path case is kept (some systems use case-sensitive ids).
    assert n.link_facts("https://ats.example.com/Job/AbC9F12345").key != n.link_facts(
        "https://ats.example.com/job/abc9f12345").key
    # A generic careers page or shared form is never evidence.
    for generic in ("https://www.example.com/careers", "https://www.example.com/apply", "https://example.com/jobs/"):
        assert not n.link_facts(generic).job_specific and not n.link_facts(generic).ids
    # An application form of a job page is that job page.
    assert n.link_facts("https://jobs.example.com/acme/3f1e2d3c-1111-4222-8333-123456789abc/apply").key == \
        n.link_facts("https://jobs.example.com/acme/3f1e2d3c-1111-4222-8333-123456789abc").key
    # Adzuna's own tracking parameters are dropped on Adzuna's host only.
    assert n.link_facts("https://www.adzuna.com/land/ad/77?se=1&v=2").key == "www.adzuna.com/land/ad/77"
    assert "se=1" in n.link_facts("https://jobs.example.com/p/77?se=1").key
    # Only http(s) links with a host.
    for bad in ("javascript:alert(1)", "ftp://example.com/1234", "/relative/1234", "", None, "https://"):
        assert n.link_facts(bad) is None


def test_declared_link_patterns():
    patterns = ({"name": "ats", "host": r"^jobs\.ats\.example$", "path": r"^/[^/]+/jobs/(\d{5,})$"},
                {"name": "ats", "query": "gh_jid", "value": r"^(\d{5,})$"})
    a = n.link_facts("https://jobs.ats.example/acme/jobs/123456", patterns)
    b = n.link_facts("https://www.acme.example/careers?gh_jid=123456", patterns)
    assert a.ids & b.ids == {"pattern:ats:123456"}


def test_identifiers_are_never_invented():
    assert n.clean_identifier(None) is None and n.clean_identifier("") is None and n.clean_identifier(True) is None
    assert n.clean_identifier("R-123") == "R-123"
    assert n.clean_identifier("<script>") is None and n.clean_identifier("x" * 101) is None
    assert n.requisition_key("REQ 12-34") is None
    assert n.requisition_key("req-1234") == n.requisition_key("REQ1234")


def test_legacy_keys_match_the_old_sqlite_lookup():
    # SQLite LOWER() lowers ASCII only; TRIM() trims spaces only.
    assert n.legacy_identity_key(" Data Analyst ", "EXAMPLE", None) == n.legacy_identity_key("data analyst", "example", "")
    assert n.legacy_identity_key("ÉCOLE", "x", "") != n.legacy_identity_key("école", "x", "")
    assert n.legacy_url_key("HTTPS://jobs.example.com/P/1?se=2") == n.legacy_url_base("https://jobs.example.com/p/1")
    assert n.legacy_url_key("https://jobs.example.com/p/1#x") != n.legacy_url_base("https://jobs.example.com/p/1")


# ---------------------------------------------------------------- descriptions

def test_description_content_ignores_markup_and_boilerplate():
    html_version = content_of(DESCRIPTION)
    plain = content_of(DESCRIPTION.replace("<p>", "").replace("</p>", "\n").replace("<li>", "- ")
                       .replace("</li>", "\n").replace("<ul>", "").replace("</ul>", ""))
    assert html_version.shingles == plain.shingles
    assert "equal" not in html_version.tokens
    snippet = content_of("The Payments team is hiring a Software Engineering Intern to join us in Baltimore, MD. "
                         "What you will do: Build and test REST APIs in Python. Write unit and integr…", partial=True)
    sim = similarity(snippet, html_version, True, False)
    assert sim.containment == 1.0 and sim.jaccard < 0.9


def test_html_and_scripts_are_text_only():
    content = content_of("<script>alert('x')</script><b>Build</b> APIs &amp; tests")
    assert "script" not in content.tokens and "build" in content.tokens and "amp" not in content.tokens


# ---------------------------------------------------------------- pairs

def test_confirmed_by_identifiers():
    feed = posting("g", provider="feed_g", source_type="employer_feed", provider_job_id="555",
                   posting_url="https://jobs.example.com/acme/jobs/555123", requisition_id="R-1")
    assert classify(feed, posting("b", provider="board_b", requisition_id="r1")).path == "C2"
    linked = posting("b2", provider="board_b", application_url="https://jobs.example.com/acme/jobs/555123?utm_x=1")
    assert classify(feed, linked).path == "C3"
    assert classify(posting("x", provider_job_id="9"), posting("y", provider_job_id="9")).path == "C1"


def test_identifier_with_different_titles_is_only_possible():
    result = classify(posting("a", provider_job_id="9", title="Software Engineer"),
                      posting("b", provider_job_id="9", title="Data Engineer"))
    assert result.classification == c.POSSIBLE and "titles differ" in result.reasons[0]


def test_hard_contradictions_win_over_identifiers():
    a = posting("a", provider="feed_g", requisition_id="R-1")
    assert classify(a, posting("b", provider="board_b", requisition_id="R-2")).contradiction == \
        "Different employer requisition IDs."
    assert classify(posting("a", provider_job_id="9", title="Senior Analyst"),
                    posting("b", provider_job_id="9", title="Junior Analyst")).classification == c.DISTINCT
    assert classify(posting("a"), posting("b", kind="sample", provider="sample")).classification == c.DISTINCT
    assert classify(posting("a", location="Remote - US"),
                    posting("b", provider="board_b", location="Remote - Canada")).classification == c.DISTINCT


def test_text_alone_or_identity_alone_never_confirms():
    # Same title, company and location, but no description and no date: possible.
    a = posting("a", description="", posted_at=None)
    b = posting("b", provider="board_b", description="", posted_at=None)
    assert classify(a, b).classification == c.POSSIBLE
    # Identical description at a different employer: distinct.
    assert classify(posting("a"), posting("b", provider="board_b", company="Other Corp")).classification == c.DISTINCT
    # Same provider: never C4.
    assert classify(posting("a", provider_job_id="1"), posting("b", provider_job_id="2")).classification == c.POSSIBLE


def test_corroborated_details_confirm_across_providers():
    full = posting("g", provider="feed_g", source_type="employer_feed")
    snippet = posting("a", provider="board_a", description_partial=True,
                      description="The Payments team is hiring a Software Engineering Intern to join us in "
                                  "Baltimore, MD. What you will do: Build and test REST APIs in Python. Write unit…")
    assert classify(full, snippet).path == "C4"
    # Dates more than seven days apart, or salaries that do not overlap: possible.
    late = {**snippet, "posted_at": "2026-12-15T08:00:00Z"}
    assert classify(full, late).classification == c.POSSIBLE
    paid = classify({**full, "salary_min": 20, "salary_max": 25}, {**snippet, "salary_min": 40, "salary_max": 45})
    assert paid.classification == c.POSSIBLE
    # A remote region stated by one side only (amendment A3).
    remote = classify({**full, "location": "Remote - US"}, {**snippet, "location": "Remote"})
    assert remote.classification == c.POSSIBLE


def test_different_cities_are_possible_only_with_near_identical_text():
    assert classify(posting("a"), posting("b", provider="board_b", location="Austin, TX")).classification == c.POSSIBLE
    other_text = posting("b", provider="board_b", location="Austin, TX", description="Stock shelves and help customers.")
    assert classify(posting("a"), other_text).classification == c.DISTINCT


# ---------------------------------------------------------------- groups

def _ids(result):
    return sorted(sorted(members) for members in result.groups.values() if len(members) > 1)


def test_transitive_conflict_is_never_combined():
    # A resembles B, B resembles C, A and C have different requisitions.
    a = posting("a", provider="feed_g", source_type="employer_feed", requisition_id="R-1",
                posting_url="https://jobs.example.com/acme/jobs/111111")
    b = posting("b", provider="board_b", application_url="https://jobs.example.com/acme/jobs/111111",
                posting_url="https://board.example/jobs/222222")
    c_ = posting("c", provider="board_x", requisition_id="R-2", posting_url="https://board.example/jobs/222222")
    result = grouping.group_postings([a, b, c_])
    assert result.group_of("a") != result.group_of("c")
    assert _ids(result) == []
    assert result.pair_outcome("a", "b") == c.POSSIBLE


def test_groups_do_not_depend_on_input_order():
    records = [
        posting("g1", provider="feed_g", source_type="employer_feed", provider_job_id="1",
                posting_url="https://jobs.example.com/acme/jobs/100001", requisition_id="R-1"),
        posting("b1", provider="board_b", application_url="https://jobs.example.com/acme/jobs/100001"),
        posting("a1", provider="board_a", description_partial=True,
                description="The Payments team is hiring a Software Engineering Intern to join us in Baltimore, MD. "
                            "What you will do: Build and test REST APIs in Python. Write unit…"),
        posting("g2", provider="feed_g", source_type="employer_feed", provider_job_id="2", requisition_id="R-2",
                title="Software Engineering Intern - Search", posting_url="https://jobs.example.com/acme/jobs/100002"),
        posting("s1", kind="sample", provider="sample"),
    ]
    first = grouping.group_postings(records)
    for seed in range(5):
        shuffled = list(records)
        random.Random(seed).shuffle(shuffled)
        again = grouping.group_postings(shuffled)
        assert _ids(again) == _ids(first)
        assert again.possible_links == first.possible_links
    assert ["a1", "b1", "g1"] in _ids(first)
    assert first.group_of("s1") == "s1"


def test_person_decisions_override_and_sample_is_never_joined():
    a, b = posting("a"), posting("b", provider="board_b", description="", posted_at=None)
    assert grouping.group_postings([a, b]).pair_outcome("a", "b") == c.POSSIBLE
    joined = grouping.group_postings([a, b], decisions=[("a", "b", "same")])
    assert joined.pair_outcome("a", "b") == c.CONFIRMED
    apart = grouping.group_postings([a, b], decisions=[("a", "b", "different")])
    assert apart.pair_outcome("a", "b") == c.DISTINCT
    sample = posting("s", kind="sample", provider="sample")
    assert grouping.group_postings([a, sample], decisions=[("a", "s", "same")]).pair_outcome("a", "s") == c.DISTINCT


def test_automatic_grouping_can_be_switched_off():
    feed = posting("g", provider="feed_g", requisition_id="R-1")
    other = posting("b", provider="board_b", requisition_id="R-1")
    assert grouping.group_postings([feed, other]).pair_outcome("g", "b") == c.CONFIRMED
    off = grouping.group_postings([feed, other], automatic=False)
    assert off.pair_outcome("g", "b") == c.POSSIBLE


def test_employer_feed_postings_with_different_ids_stay_apart():
    """Amendment A2: two postings of one employer's own system are separate openings."""
    g1 = posting("g1", provider="feed_g", source_type="employer_feed", provider_job_id="1")
    g2 = posting("g2", provider="feed_g", source_type="employer_feed", provider_job_id="2")
    bridge = posting("a", provider="board_a")
    result = grouping.group_postings([g1, g2, bridge])
    assert result.group_of("g1") != result.group_of("g2")


def test_malformed_and_oversized_postings_do_not_break_grouping():
    weird = [
        posting("x1", title=None, company=None, location=None, description=None, posted_at="not a date"),
        posting("x2", title="", company="", provider_job_id={"nested": 1}, salary_min="lots", salary_max=-5),
        posting("x3", description="word " * 60000, posting_url="javascript:alert(1)"),
        posting("x4", title="<img src=x onerror=alert(1)>", location="🙂", application_url="https://" + "a" * 3000),
    ]
    result = grouping.group_postings(weird)
    assert set(result.membership) == {"x1", "x2", "x3", "x4"}
