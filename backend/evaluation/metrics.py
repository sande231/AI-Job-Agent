"""
Standard evaluation measures, written out so they are easy to check.

- precision = correct found / everything found
- recall    = correct found / everything that should have been found
- F1        = the balance of the two (harmonic mean)
- precision@k: share of the top k results that are relevant
- nDCG@k:   ranking quality from 0 to 1; 1 means the best possible order
- MRR:      1 / position of the first relevant result
"""

import math


def safe_ratio(numerator, denominator):
    """None (not 0) when there is nothing to measure."""
    return None if denominator == 0 else numerator / denominator


def prf(true_positives, false_positives, false_negatives):
    precision = safe_ratio(true_positives, true_positives + false_positives)
    recall = safe_ratio(true_positives, true_positives + false_negatives)

    if precision is None or recall is None or precision + recall == 0:
        f1 = None if precision is None or recall is None else 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": rounded(precision),
        "recall": rounded(recall),
        "f1": rounded(f1),
    }


def compare_sets(found, expected, ignore=()):
    """TP / FP / FN lists, ignoring names that are neither right nor wrong."""
    ignore = set(ignore)
    found = set(found) - ignore
    expected = set(expected) - ignore

    return {
        "true_positives": sorted(found & expected),
        "false_positives": sorted(found - expected),
        "false_negatives": sorted(expected - found),
    }


def precision_at_k(ranked_ids, grades, k, relevant_from=2):
    top = ranked_ids[:k]

    if not top:
        return None

    return sum(1 for job_id in top if grades.get(job_id, 0) >= relevant_from) / len(top)


def dcg(gains):
    return sum((2 ** gain - 1) / math.log2(index + 2) for index, gain in enumerate(gains))


def ndcg_at_k(ranked_ids, grades, k):
    actual = dcg([grades.get(job_id, 0) for job_id in ranked_ids[:k]])
    ideal = dcg(sorted(grades.values(), reverse=True)[:k])

    return None if ideal == 0 else actual / ideal


def reciprocal_rank(ranked_ids, grades, relevant_from=2):
    for index, job_id in enumerate(ranked_ids):
        if grades.get(job_id, 0) >= relevant_from:
            return 1 / (index + 1)

    return 0.0


def rank_by_score(scores):
    """
    Job ids from highest to lowest score. Ties keep the dataset order (the
    order a list sorted by score alone would keep), so results are stable.
    """
    order = list(scores)
    return sorted(order, key=lambda job_id: (-scores[job_id], order.index(job_id)))


def mean(values):
    values = [value for value in values if value is not None]
    return None if not values else sum(values) / len(values)


def rounded(value, digits=3):
    return None if value is None else round(value, digits)


def _tie_blocks(scores):
    """[[job ids with one score], ...] from the highest score down."""
    blocks = {}
    for job_id, score in scores.items():
        blocks.setdefault(score, []).append(job_id)
    return [blocks[score] for score in sorted(blocks, reverse=True)]


def tie_aware_metrics(scores, grades, k_precision=5, k_ndcg=10, relevant_from=2):
    """
    Expected precision@k, nDCG@k and reciprocal rank when jobs with the
    same score are put in a random order (Phase 3C.1). Exact, not sampled:
    every job of a tied block is equally likely at each of the block's
    positions, so the expected gain at a position is the block's mean gain;
    the reciprocal rank uses the distribution of the first relevant job's
    position inside its block. rank_by_score keeps the dataset order
    instead, which can flatter or penalise a matcher by luck.
    """
    blocks = _tie_blocks(scores)
    position = 0
    hits = 0.0
    gain = 0.0
    expected_rr = None

    for block in blocks:
        size = len(block)
        relevant = sum(1 for job_id in block if grades.get(job_id, 0) >= relevant_from)
        mean_gain = sum(2 ** grades.get(job_id, 0) - 1 for job_id in block) / size
        for offset in range(size):
            spot = position + offset
            if spot < k_precision:
                hits += relevant / size
            if spot < k_ndcg:
                gain += mean_gain / math.log2(spot + 2)
        if expected_rr is None and relevant:
            # P(first relevant job at offset j) = C(size-1-j, relevant-1) / C(size, relevant)
            total = math.comb(size, relevant)
            expected_rr = sum(
                math.comb(size - 1 - j, relevant - 1) / total / (position + j + 1)
                for j in range(size - relevant + 1)
            )
        position += size

    ideal = dcg(sorted(grades.values(), reverse=True)[:k_ndcg])
    return {
        "precision_at_5": hits / min(k_precision, len(scores)) if scores else None,
        "ndcg_at_10": None if ideal == 0 else gain / ideal,
        "mrr": expected_rr if expected_rr is not None else 0.0,
    }
