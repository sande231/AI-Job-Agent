"""
Phase 4B: classify a pair of source postings as CONFIRMED, POSSIBLE or
DISTINCT, exactly as written in the decision policy frozen before this
code (evaluation/ground_truth/phase4b_decision_policy.md, sections 3-4,
with amendment A1). Each result says why, in words the person can read.

Nothing here needs candidate data, AI or the network: only the two
postings (and, for employer boilerplate, the other saved postings).
"""

from dataclasses import dataclass, field

from services.duplicates import normalize as n
from services.duplicates.text import Content, content_of, similarity

CONFIRMED = "confirmed"
POSSIBLE = "possible"
DISTINCT = "distinct"

# Thresholds (policy section 4), fixed before any rule ran on data.
FULL_MIN_TOKENS = 60
FULL_MIN_JACCARD = 0.90
PARTIAL_MIN_TOKENS = 20
PARTIAL_MIN_CONTAINMENT = 0.90
MAX_DAYS_APART = 7
POSSIBLE_TITLE_JACCARD = 0.5
POSSIBLE_TEXT_JACCARD = 0.50
POSSIBLE_CONTAINMENT = 0.70
POSSIBLE_CONTAINMENT_TOKENS = 15
OTHER_CITY_TEXT_JACCARD = 0.80

# Shown for a missing company before Phase 4B; never an employer.
PLACEHOLDER_COMPANIES = {"unknown company", "company not provided", ""}

# Paths of CONFIRMED (strongest first): used for explanations and order.
PATH_TEXT = {
    "C1": "Same posting ID from the same job board.",
    "C2": "Same employer requisition ID.",
    "C3": "Same job-specific application link.",
    "C4": "Same employer, title and location, with a matching job description and posting date.",
}


@dataclass
class Posting:
    """One source posting, normalized for comparison. The record is kept as given."""
    key: object
    record: dict
    kind: str
    provider: str
    source_type: str
    provider_job_id: str
    employer: str
    title: n.TitleFacts
    location: n.LocationFacts
    links: tuple
    link_ids: frozenset
    requisition: str
    partial: bool
    empty: bool
    sentences: tuple
    posted: int
    salary: tuple
    schedule: str
    content: Content = field(default=None)

    def completeness(self):
        """Less complete first: partial before complete, then fewer content tokens."""
        return (0 if self.partial or self.empty else 1, self.content.size if self.content else 0)


def build_posting(record, patterns=()):
    from services.duplicates.text import sentences

    company = record.get("company")
    employer = n.employer_key(company)
    if employer in PLACEHOLDER_COMPANIES:
        employer = None
    title = n.title_facts(record.get("title"))
    links = tuple(f for f in (n.link_facts(record.get("posting_url"), patterns),
                              n.link_facts(record.get("application_url"), patterns)) if f)
    description = record.get("description") or ""
    kind = record.get("kind") or "live"
    return Posting(
        key=record["key"], record=record, kind=kind, provider=record.get("provider") or "",
        source_type=record.get("source_type") or "", provider_job_id=n.clean_identifier(record.get("provider_job_id")),
        employer=employer, title=title, location=n.location_facts(record.get("location"), title),
        links=links, link_ids=frozenset().union(*(f.ids for f in links)) if links else frozenset(),
        requisition=n.requisition_key(record.get("requisition_id")),
        partial=bool(record.get("description_partial")), empty=not description.strip(),
        sentences=tuple(sentences(description)), posted=n.posted_day(record.get("posted_at")),
        salary=n.salary_range(record.get("salary_min"), record.get("salary_max")),
        schedule=n.schedule_class(record.get("employment_type")),
    )


def finish_posting(posting, employer_boilerplate=frozenset()):
    posting.content = content_of(posting.record.get("description"), employer_boilerplate, posting.partial)
    return posting


@dataclass(frozen=True)
class PairResult:
    classification: str
    path: str = None            # C1-C4 for CONFIRMED (and the identifier behind a POSSIBLE)
    reasons: tuple = ()
    contradiction: str = None   # the hard contradiction behind a DISTINCT, if any

    def public(self):
        return {"classification": self.classification, "path": self.path, "reasons": list(self.reasons),
                "contradiction": self.contradiction}


def hard_contradiction(p, q):
    """Policy section 3 (also used for group consistency)."""
    if p.kind != q.kind and (p.kind == "sample" or q.kind == "sample"):
        return "Sample data is never the same as a live posting."
    relation = n.employer_relation(p.employer, q.employer)
    if relation == "same" and p.requisition and q.requisition and p.requisition != q.requisition:
        return "Different employer requisition IDs."
    title = n.title_contradiction(p.title, q.title)
    if title:
        return title[0].upper() + title[1:] + "."
    if n.location_relation(p.location, q.location) == "region_conflict":
        return "Remote openings for different regions."
    if relation == "different":
        return "Different employers."
    return None


def classify(p, q):
    hard = hard_contradiction(p, q)
    if hard:
        return PairResult(DISTINCT, reasons=(hard,), contradiction=hard)

    relation = n.employer_relation(p.employer, q.employer)
    same_core = p.title.core == q.title.core and bool(p.title.core)

    # Strong identifiers (C1-C3).
    identifier = None
    if p.provider and p.provider == q.provider and p.provider_job_id and p.provider_job_id == q.provider_job_id:
        identifier = "C1"
    elif relation == "same" and p.requisition and p.requisition == q.requisition:
        identifier = "C2"
    elif relation in ("same", "initials") and p.link_ids & q.link_ids:
        identifier = "C3"
    if identifier:
        if same_core:
            return PairResult(CONFIRMED, identifier, (PATH_TEXT[identifier],))
        return PairResult(POSSIBLE, identifier, (PATH_TEXT[identifier][:-1] + ", but the job titles differ. "
                                                 "Review before grouping.",))

    sim = similarity(p.content, q.content, p.partial, q.partial)
    location = n.location_relation(p.location, q.location)

    # C4: corroborated details.
    if (p.provider != q.provider and relation == "same" and same_core
            and p.title.features() == q.title.features() and location == "compatible" and _same_remote_region(p, q)
            and _description_agrees(p, q, sim) and _dates_agree(p, q) and _salaries_agree(p, q)):
        return PairResult(CONFIRMED, "C4", (PATH_TEXT["C4"],))

    # Step 4: possible duplicates.
    if location == "different_cities":
        if sim.jaccard >= OTHER_CITY_TEXT_JACCARD:
            return PairResult(POSSIBLE, reasons=("Similar job description, different locations. Review before grouping.",))
        return PairResult(DISTINCT, reasons=("Different locations.",))
    if relation in ("same", "initials", "agency"):
        reasons = []
        title_overlap = n.token_jaccard(p.title.core_tokens, q.title.core_tokens)
        if title_overlap >= POSSIBLE_TITLE_JACCARD:
            reasons.append("Same job title at the same employer." if same_core else "Similar job title at the same employer.")
        if sim.jaccard >= POSSIBLE_TEXT_JACCARD:
            reasons.append("Similar job description.")
        elif sim.containment >= POSSIBLE_CONTAINMENT and sim.shorter_tokens >= POSSIBLE_CONTAINMENT_TOKENS:
            reasons.append("One description is a shorter version of the other.")
        if reasons:
            if relation == "initials":
                reasons.append("The company names may be an abbreviation of each other.")
            elif relation == "agency":
                reasons.append("One listing is from a staffing agency.")
            if location == "compatible" and title_overlap >= POSSIBLE_TITLE_JACCARD:
                reasons.append("Same location.")
            reasons.append("Not enough evidence to group them automatically. Review before grouping.")
            return PairResult(POSSIBLE, reasons=tuple(reasons))
    return PairResult(DISTINCT, reasons=("Too little in common.",))


def _same_remote_region(p, q):
    """Amendment A3: for remote postings the region is the location; C4
    needs it stated the same way by both (or by neither)."""
    remote_p = p.location.arrangement == "remote" and not p.location.cities
    remote_q = q.location.arrangement == "remote" and not q.location.cities
    if remote_p and remote_q:
        return p.location.region == q.location.region
    return True


def _description_agrees(p, q, sim):
    if p.empty or q.empty:
        return False
    if not p.partial and not q.partial:
        return min(p.content.size, q.content.size) >= FULL_MIN_TOKENS and sim.jaccard >= FULL_MIN_JACCARD
    return sim.shorter_tokens >= PARTIAL_MIN_TOKENS and sim.containment >= PARTIAL_MIN_CONTAINMENT


def _dates_agree(p, q):
    return p.posted is not None and q.posted is not None and abs(p.posted - q.posted) <= MAX_DAYS_APART


def _salaries_agree(p, q):
    if p.salary is None or q.salary is None:
        return True
    return p.salary[0] <= q.salary[1] and q.salary[0] <= p.salary[1]
