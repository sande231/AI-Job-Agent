"""
One place for the match-score policy (Phase 3B).

Score classification (presentation labels)
    70-100  Strong match
    55-69   Moderate match
    0-54    Low match

These are the thresholds discovery has always used, kept as PROVISIONAL
product thresholds. They are not probabilities and have not been checked
against real outcomes. A job whose analysis is missing, failed, not
enough information or unverified gets NO label at all.

Recommendation status (what Discover lists where) is a separate policy:
it decides which system status a discovered job gets after an analysis.
It never touches a status the user chose (Saved, Applied, ...).

ANALYSIS_VERSION is stored with every analysis. When the rules here or
the analysis checks change, bump it: older analyses are then shown as
"made with earlier matching rules".

Phase 3G.1: the one-step AI job analysis (POST /discovered-jobs/{id}/reanalyze)
is retired, so no new analysis is made here any more. Saved analyses keep
their status and version; the free local match (job_matching) is what the
app shows and ranks by. LOW_MATCH and the other statuses stay for those
saved records.
"""

import math


STRONG_MIN = 70
MODERATE_MIN = 55

STRONG = "strong"
MODERATE = "moderate"
LOW = "low"

CATEGORY_LABELS = {
    STRONG: "Strong match",
    MODERATE: "Moderate match",
    LOW: "Low match",
}

# Bumped whenever validation, evidence checks or the prompt change.
# None (older rows) counts as an earlier version.
ANALYSIS_VERSION = "3b.1"

# System statuses of a discovered job (set by discovery / analysis).
DISCOVERED = "Discovered"      # strong match, verified
REVIEW = "Review"              # moderate match, or strong but needs a look
LOW_MATCH = "Low match"        # reanalyzed below the moderate threshold
NEEDS_REVIEW = "Needs review"  # not enough information, or unverified claims

SYSTEM_STATUSES = (DISCOVERED, REVIEW, LOW_MATCH, NEEDS_REVIEW)
RECOMMENDED_STATUSES = (DISCOVERED, REVIEW)


def valid_score(score):
    """A finite, non-boolean number from 0 to 100."""
    return (
        isinstance(score, (int, float))
        and not isinstance(score, bool)
        and math.isfinite(score)
        and 0 <= score <= 100
    )


def match_category(score):
    """strong / moderate / low, or None when there is no usable score."""
    if not valid_score(score):
        return None

    if score >= STRONG_MIN:
        return STRONG

    if score >= MODERATE_MIN:
        return MODERATE

    return LOW


def category_label(category):
    return CATEGORY_LABELS.get(category)


def recommendation_status(score, reliable=True, needs_review=False):
    """
    The system status for a discovered job after a successful analysis.

    reliable=False (claims that could not be verified) or no usable score:
    NEEDS_REVIEW. needs_review=True (for example the posting contains
    text that looks like instructions to an AI): at most REVIEW, never
    the strongest recommendation.
    """
    category = match_category(score)

    if not reliable or category is None:
        return NEEDS_REVIEW

    if category == STRONG:
        return REVIEW if needs_review else DISCOVERED

    if category == MODERATE:
        return REVIEW

    return LOW_MATCH
