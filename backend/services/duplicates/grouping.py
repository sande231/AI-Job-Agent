"""
Phase 4B: groups of source postings that are the same opportunity.

Nothing is stored here: groups are recomputed from the saved postings and
the person's own decisions, so every original posting is kept and a group
can always be taken apart. The result does not depend on the order of the
postings (policy section 6):

1. Only plausible pairs are compared (candidate blocks, section 5).
2. Components of identifier edges (C1-C3) and the person's "same"
   decisions. A component holding a conflict (a hard contradiction between
   two members, or the person's "different" decision) loses its automatic
   edges.
3. C4 edges are added only for a less complete posting whose C4 partners
   all lie in one component; a component that would then hold a conflict
   loses its C4 edges.
4. POSSIBLE pairs across groups mark the groups as possible duplicates.

With automatic=False (the gate of policy section 9 not passed), no group
is formed automatically: every CONFIRMED pair is shown as possible.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from services.duplicates import classify as c

RULES_VERSION = "4b.1"
MAX_BLOCK = 200
EMPLOYER_BOILERPLATE_TITLES = 3

SAME = "same"
DIFFERENT = "different"


class _Union:
    def __init__(self, keys):
        self.parent = {k: k for k in keys}

    def find(self, k):
        root = k
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[k] != root:
            self.parent[k], k = root, self.parent[k]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            # The smaller key is the root: the result does not depend on order.
            if _sort_key(rb) < _sort_key(ra):
                ra, rb = rb, ra
            self.parent[rb] = ra

    def components(self):
        out = defaultdict(list)
        for k in self.parent:
            out[self.find(k)].append(k)
        return {root: sorted(members, key=_sort_key) for root, members in out.items()}


def _sort_key(key):
    return (0, key, "") if isinstance(key, int) else (1, 0, str(key))


def _pair(a, b):
    return (a, b) if _sort_key(a) <= _sort_key(b) else (b, a)


@dataclass
class GroupingResult:
    postings: dict
    groups: dict                       # group id -> member keys (sorted)
    membership: dict                   # key -> group id
    pair_results: dict                 # (a, b) -> PairResult for compared pairs
    possible_links: dict               # group id -> {other group id: [reasons]}
    demoted: dict                      # (a, b) -> why an automatic edge was not used
    manual_pairs: dict                 # (a, b) -> "same" / "different"
    comparisons: int = 0
    skipped_blocks: int = 0
    automatic: bool = True
    edges: dict = field(default_factory=dict)   # (a, b) -> path, the edges that formed groups

    def group_of(self, key):
        return self.membership[key]

    def compared(self, a, b):
        return _pair(a, b) in self.pair_results

    def pair_outcome(self, a, b):
        ga, gb = self.membership[a], self.membership[b]
        if ga == gb:
            return c.CONFIRMED
        if gb in self.possible_links.get(ga, {}):
            return c.POSSIBLE
        return c.DISTINCT

    def explain(self, a, b):
        pair = _pair(a, b)
        result = self.pair_results.get(pair)
        out = {"outcome": self.pair_outcome(a, b),
               "classification": result.classification if result else "not compared",
               "path": result.path if result else None,
               "reasons": list(result.reasons) if result else ["Not compared (nothing in common to compare)."]}
        if pair in self.demoted:
            out["not_grouped_because"] = self.demoted[pair]
        if pair in self.manual_pairs:
            out["manual"] = self.manual_pairs[pair]
        return out


def _blocks(postings):
    blocks = defaultdict(list)
    for p in postings:
        prefix = "sample" if p.kind == "sample" else "live"
        keys = set()
        if p.provider_job_id:
            keys.add(("pid", p.provider, p.provider_job_id))
        if p.employer and p.requisition:
            keys.add(("req", p.employer, p.requisition))
        for link in p.link_ids:
            keys.add(("link", link))
        core = p.title.core
        if p.employer and core:
            keys.add(("et", p.employer, core))
            keys.add(("ets", p.employer, " ".join(sorted(p.title.core_tokens))))
        if p.employer and p.content is not None:
            for value in p.content.sketch:
                keys.add(("ed", p.employer, value))
        if core:
            for city, _ in p.location.cities:
                keys.add(("tc", core, city))
        for key in keys:
            blocks[(prefix,) + key].append(p.key)
    return blocks


def employer_boilerplate(postings):
    """Per employer: sentences found in postings of 3+ different core titles."""
    seen = defaultdict(lambda: defaultdict(set))
    for p in postings:
        if not p.employer:
            continue
        for sentence in set(p.sentences):
            seen[p.employer][sentence].add(p.title.core)
    return {employer: frozenset(s for s, titles in sentences.items() if len(titles) >= EMPLOYER_BOILERPLATE_TITLES)
            for employer, sentences in seen.items()}


EMPLOYER_SOURCES = ("employer_feed", "public_board")


def _separate_employer_postings(p, q, linked):
    """Amendment A2: an employer's own system lists separate openings as
    separate postings. Two of its postings with different ids are not one
    opportunity unless an identifier links them directly."""
    if (p.provider == q.provider and p.source_type in EMPLOYER_SOURCES and p.provider_job_id
            and q.provider_job_id and p.provider_job_id != q.provider_job_id and not linked):
        return "The employer's own job system lists these as separate postings."
    return None


def group_postings(records, decisions=(), url_patterns=(), automatic=True):
    """
    records: dicts with a unique "key" and the posting fields (see
    classify.build_posting). decisions: (key_a, key_b, "same"/"different")
    made by the person, already filtered to active ones.
    """
    postings = [c.build_posting(r, url_patterns) for r in records]
    postings.sort(key=lambda p: _sort_key(p.key))
    boilerplate = employer_boilerplate(postings)
    for p in postings:
        c.finish_posting(p, boilerplate.get(p.employer, frozenset()))
    by_key = {p.key: p for p in postings}

    # 1. Candidate pairs.
    pairs = set()
    skipped = 0
    for members in _blocks(postings).values():
        if len(members) < 2:
            continue
        if len(members) > MAX_BLOCK:
            skipped += 1
            continue
        members = sorted(set(members), key=_sort_key)
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                pairs.add((a, b))
    results = {pair: c.classify(by_key[pair[0]], by_key[pair[1]]) for pair in sorted(pairs, key=lambda x: (
        _sort_key(x[0]), _sort_key(x[1])))}

    manual = {}
    for a, b, decision in decisions:
        if a in by_key and b in by_key and a != b:
            manual[_pair(a, b)] = decision
    # Sample and live postings are never joined, even by the person.
    for pair, decision in list(manual.items()):
        if decision == SAME and (by_key[pair[0]].kind == "sample") != (by_key[pair[1]].kind == "sample"):
            del manual[pair]

    keys = [p.key for p in postings]
    same_edges = [pair for pair, d in manual.items() if d == SAME]
    different = {pair for pair, d in manual.items() if d == DIFFERENT}

    # The person's own groups (always kept).
    person = _Union(keys)
    for a, b in same_edges:
        person.union(a, b)

    linked_by_identifier = {pair for pair, r in results.items()
                            if r.classification == c.CONFIRMED and r.path in ("C1", "C2", "C3")}

    def conflict(members):
        """A pair in these members that must stay apart (not joined by the person)."""
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                if person.find(a) == person.find(b):
                    continue
                if _pair(a, b) in different:
                    return "You marked these as different jobs."
                why = c.hard_contradiction(by_key[a], by_key[b]) or \
                    _separate_employer_postings(by_key[a], by_key[b], _pair(a, b) in linked_by_identifier)
                if why:
                    return why
        return None

    identifier_edges = [pair for pair, r in results.items()
                        if r.classification == c.CONFIRMED and r.path in ("C1", "C2", "C3") and pair not in different]
    c4_edges = [pair for pair, r in results.items()
                if r.classification == c.CONFIRMED and r.path == "C4" and pair not in different]
    demoted = {}
    edges = {pair: "manual" for pair in same_edges}
    if not automatic:
        for pair in identifier_edges + c4_edges:
            demoted[pair] = "Automatic grouping is turned off."
        identifier_edges, c4_edges = [], []

    # 2. Identifier components.
    stage = _Union(keys)
    for a, b in same_edges + identifier_edges:
        stage.union(a, b)
    kept_identifier = []
    for members in stage.components().values():
        if len(members) < 2:
            continue
        member_set = set(members)
        inside = [pair for pair in identifier_edges if pair[0] in member_set]
        why = conflict(members)
        if why:
            for pair in inside:
                demoted[pair] = why
        else:
            kept_identifier.extend(inside)
    base = _Union(keys)
    for a, b in same_edges + kept_identifier:
        base.union(a, b)
    for pair in kept_identifier:
        edges[pair] = results[pair].path

    # 3. C4 edges, uniqueness on the less complete posting.
    partners = defaultdict(set)
    for a, b in c4_edges:
        partners[a].add(b)
        partners[b].add(a)
    c4_set = set(c4_edges)

    def fits_one_group(key):
        """Its C4 partners (outside its own component) form one group:
        joined by identifier edges or by C4 edges among themselves."""
        own = base.find(key)
        outside = sorted((k for k in partners[key] if base.find(k) != own), key=_sort_key)
        if not outside:
            return True
        among = _Union(outside)
        for i, x in enumerate(outside):
            for y in outside[i + 1:]:
                if base.find(x) == base.find(y) or _pair(x, y) in c4_set:
                    among.union(x, y)
        return len(among.components()) == 1

    accepted = []
    for a, b in c4_edges:
        pa, pb = by_key[a], by_key[b]
        weaker = a if (pa.completeness(), _sort_key(a)) <= (pb.completeness(), _sort_key(b)) else b
        if fits_one_group(weaker):
            accepted.append((a, b))
        elif base.find(a) != base.find(b):
            demoted[(a, b)] = "This posting fits more than one opening, so it was not grouped automatically."
    final = _Union(keys)
    for a, b in same_edges + kept_identifier + accepted:
        final.union(a, b)
    keep_c4 = []
    for members in final.components().values():
        member_set = set(members)
        inside = [pair for pair in accepted if pair[0] in member_set]
        if not inside:
            continue
        why = conflict(members)
        if why:
            for pair in inside:
                demoted[pair] = why
        else:
            keep_c4.extend(inside)
    final = _Union(keys)
    for a, b in same_edges + kept_identifier + keep_c4:
        final.union(a, b)
    for pair in keep_c4:
        edges[pair] = "C4"

    components = final.components()
    membership = {}
    groups = {}
    for members in components.values():
        gid = members[0]
        groups[gid] = members
        for k in members:
            membership[k] = gid

    # 4. Possible links between groups.
    links = defaultdict(dict)
    for pair, result in results.items():
        if pair in different:
            continue
        ga, gb = membership[pair[0]], membership[pair[1]]
        if ga == gb:
            continue
        if result.classification == c.POSSIBLE or pair in demoted:
            reasons = list(result.reasons)
            if pair in demoted:
                reasons = reasons[:1] + [demoted[pair]]
            for x, y in ((ga, gb), (gb, ga)):
                links[x].setdefault(y, reasons)
    # The person's "different" decision ends a possible link between the two
    # groups only when every pair across them was marked different.
    for ga in list(links):
        for gb in list(links[ga]):
            across = [(_pair(a, b)) for a in groups[ga] for b in groups[gb]]
            if across and all(pair in different for pair in across):
                del links[ga][gb]

    return GroupingResult(postings=by_key, groups=groups, membership=membership, pair_results=results,
                          possible_links=dict(links), demoted=demoted, manual_pairs=manual,
                          comparisons=len(pairs), skipped_blocks=skipped, automatic=automatic, edges=edges)
