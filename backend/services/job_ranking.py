"""
Ordering saved jobs by local match. A fixed, lexicographic order - each
key only decides between jobs that are equal on every key before it. No
weights, no totals, no probabilities.

The app's order (POLICY_VERSION 3f.1, policy "flexible_steps";
docs/PHASE3E_RANKING_POLICY.md explains each key, and the Phase 3F section
why it replaced the Phase 3E order):

  1. jobs out of the main list come last: a strict ("only") preference
     broken, or an excluded keyword (shown under "Filtered out")
  2. step: the label (Strong, Good, Worth reviewing, Limited, Not enough
     information), one step lower for each flexible preference conflict
     - but never below the step just after Worth reviewing
  3. fewer qualification gaps (years, degree, enrollment, graduation
     window, level)
  4. fewer required skills not matched (no evidence, needs review,
     excluded)
  5. more required skills matched
  6. more of them verified (work, projects, courses, certifications)
  7. career area: matches, related, earlier work, unclear, different
  8. more preferred skills matched
  9. fewer preference mismatches, then more preferences aligned
 10. newer posting first, then the job id (stable)

The Phase 3E policies ("3e", "career_first", "preferences_last") and the
other Phase 3F candidates are kept for the offline ranking comparisons
(docs/PHASE3E_EVALUATION.md, docs/PHASE3F_EVALUATION.md).
"""

POLICY_VERSION = "3f.1"

_SKILLS = ("gaps", "missing", "-covered", "-verified")
_AFTER = ("-preferred_covered", "pref_conflicts", "-pref_aligned")

POLICIES = {
    # Phase 3E policies, unchanged ("keyword" = any excluded keyword and
    # "label" = the Phase 3E label, where a hard conflict was a label).
    "3e": ("keyword", "label") + _SKILLS + ("career",) + _AFTER,
    "career_first": ("keyword", "label", "career") + _SKILLS + _AFTER,
    "preferences_last": ("keyword", "technical", "career") + _SKILLS + ("-preferred_covered", "hard_conflicts",
                                                                       "pref_conflicts", "-pref_aligned"),
    # Phase 3F candidates (docs/PHASE3E_RANKING_POLICY.md, Phase 3F section).
    "career_level": ("keyword", "label", "career", "level_fit") + _SKILLS + _AFTER,
    "flexible": ("hidden", "tier_flex") + _SKILLS + ("career",) + _AFTER,
    "flexible_conflicts_first": ("hidden", "tier_flex", "flex_conflicts") + _SKILLS + ("career",) + _AFTER,
    "flexible_steps": ("hidden", "tier_steps") + _SKILLS + ("career",) + _AFTER,
    "flexible_steps_conflicts_first": ("hidden", "tier_steps", "flex_conflicts") + _SKILLS + ("career",) + _AFTER,
    "flexible_last": ("hidden", "technical") + _SKILLS + ("career", "-preferred_covered", "flex_conflicts",
                                                          "pref_conflicts", "-pref_aligned"),
}
POLICIES["default"] = POLICIES["flexible_steps"]
DEFAULT_POLICY = "default"


def _value(order, key):
    if key.startswith("-"):
        return -order[key[1:]]
    return order[key]


class _Desc:
    """Reverses the order of one string key inside a tuple (newest first)."""

    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value

    def __lt__(self, other):
        return self.value > other.value

    def __eq__(self, other):
        return self.value == other.value


def tie_key(result, policy=DEFAULT_POLICY):
    """The keys that decide the order; equal keys mean the jobs are tied."""
    return tuple(_value(result["_order"], key) for key in POLICIES[policy])


def sort_key(result, posted_at, job_id, policy=DEFAULT_POLICY):
    return tie_key(result, policy) + (_Desc(posted_at or ""), str(job_id))


def rank(items, policy=DEFAULT_POLICY):
    """
    items: [(job_id, posted_at, result)]. Returns the job ids in order and
    sets result["rank"] (1 = first) and result["tied_with_next"] (the
    next job is equal on every matching key; only the date or id decided).
    """
    keyed = sorted(items, key=lambda item: sort_key(item[2], item[1], item[0], policy))
    ordered = []
    for index, (job_id, _, result) in enumerate(keyed):
        result["rank"] = index + 1
        nxt = keyed[index + 1] if index + 1 < len(keyed) else None
        result["tied_with_next"] = bool(nxt) and tie_key(result, policy) == tie_key(nxt[2], policy)
        ordered.append(job_id)
    return ordered
