"""
Phase 4B: local description similarity (no AI, no downloads, no network).

A description is reduced to its content: HTML removed, generic
boilerplate sentences removed (equal opportunity, accommodation, benefits,
background checks, "apply now"), and - when a collection of postings is
known - an employer's own repeated text (a sentence found in postings of
three or more different job titles of the same employer). The content is
compared as word 3-shingles: Jaccard similarity, and containment of a
snippet in a longer text. Why two descriptions were judged similar is
returned with the numbers.
"""

import hashlib
import html
import re
from dataclasses import dataclass

from services.duplicates.normalize import fold

SHINGLE = 3

_TAG_BREAK = re.compile(r"<\s*(br|/p|/li|/div|/h\d|li|p|div|h\d|ul|/ul|ol|/ol|tr|/tr)\b[^>]*>", re.I)
_TAG = re.compile(r"<[^>]{0,500}>")
# A heading such as "What you will do:" is its own sentence whether the
# source wrote it as a paragraph (HTML) or ran it into the next line.
_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+|\n+")
_WORD = re.compile(r"[0-9a-z]+")

BOILERPLATE = re.compile(
    r"equal (employment )?opportunity|\beeo\b|affirmative action|without regard to|reasonable accommodation"
    r"|accommodations? (are|is) available|benefits (include|package)|401\s*\(?k\)?|medical, dental"
    r"|dental and vision|paid time off|tuition (assistance|reimbursement)|background (check|screening)"
    r"|drug (test|screen)|e-?verify|apply now|click apply|to apply,|how to apply|all qualified applicants",
    re.I,
)


def plain_text(description):
    text = str(description or "")
    if "<" in text and ">" in text:
        text = _TAG_BREAK.sub("\n", text)
        text = _TAG.sub(" ", text)
    text = html.unescape(text)
    return text.replace("\u2026", " ").replace("\xa0", " ")


def sentences(description):
    """Normalized sentences (folded, single-spaced)."""
    out = []
    for raw in _SENTENCE_END.split(plain_text(description)):
        words = _WORD.findall(fold(raw))
        if words:
            out.append(" ".join(words))
    return out


def is_generic_boilerplate(sentence):
    return bool(BOILERPLATE.search(sentence))


@dataclass(frozen=True)
class Content:
    tokens: tuple
    shingles: frozenset
    sketch: tuple          # the three smallest shingle hashes (for candidate blocks)

    @property
    def size(self):
        return len(self.tokens)


def _stable_hash(text):
    return int.from_bytes(hashlib.blake2b(text.encode(), digest_size=8).digest(), "big")


def content_of(description, employer_boilerplate=frozenset(), partial=False):
    tokens = []
    parts = sentences(description)
    for index, sentence in enumerate(parts):
        if is_generic_boilerplate(sentence) or sentence in employer_boilerplate:
            continue
        words = sentence.split()
        if partial and index == len(parts) - 1 and words:
            words = words[:-1]  # a snippet's last word may be cut
            # A cut-off sentence that begins the employer's repeated text
            # (a truncated company introduction) is that text too.
            start = " ".join(words)
            if start and any(b.startswith(start) for b in employer_boilerplate):
                continue
        tokens.extend(words)
    shingles = frozenset(" ".join(tokens[i:i + SHINGLE]) for i in range(len(tokens) - SHINGLE + 1)) \
        if len(tokens) >= SHINGLE else frozenset()
    sketch = tuple(sorted(_stable_hash(s) for s in shingles)[:3])
    return Content(tokens=tuple(tokens), shingles=shingles, sketch=sketch)


@dataclass(frozen=True)
class Similarity:
    jaccard: float
    containment: float      # of the shorter (or partial) side in the other
    shorter_tokens: int
    both_tokens: tuple

    def describe(self):
        return f"text overlap {self.jaccard:.2f}, containment {self.containment:.2f}"


def similarity(a, b, a_partial=False, b_partial=False):
    if not a.shingles or not b.shingles:
        return Similarity(0.0, 0.0, min(a.size, b.size), (a.size, b.size))
    common = len(a.shingles & b.shingles)
    jaccard = common / len(a.shingles | b.shingles)
    if a_partial != b_partial:
        inner = a if a_partial else b
    else:
        inner = a if a.size <= b.size else b
    containment = common / len(inner.shingles)
    return Similarity(jaccard, containment, inner.size, (a.size, b.size))
