"""
Text from a resume PDF (local, pypdf only: no OCR, no outside service).

extract_pdf() returns the text plus what was done to it:
- repeated page headers/footers ("Name · Resume", "Page 2 of 3") are
  removed after the first page, so they are not read as content;
- a page laid out in two clearly separated columns (a sidebar) is read
  column by column instead of across both columns, with lines that were
  wrapped inside a narrow column joined again. Other layouts are read the
  way pypdf reads them. Two-column support is limited to clearly
  separated columns and has only been checked on generated PDFs.

A PDF with no text layer (a scan or an image) gives empty text: the
upload then explains that and offers manual entry.
"""

import re

from pypdf import PdfReader

_PAGE_MARK = re.compile(r"^\s*(?:page\s+\d+(?:\s+of\s+\d+)?|\d+\s*/\s*\d+|-\s*\d+\s*-)\s*$", re.IGNORECASE)
_BULLET = re.compile(r"^\s*(?:[-*•·●▪◦‣–—]|\d{1,2}[.)])\s+")
_DATE_ONLY = re.compile(
    r"^\s*(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?\d{4}"
    r"(?:\s*[–—-]\s*(?:(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?\d{4}|present|current))?\s*$",
    re.IGNORECASE)


def extract_text_from_pdf(file):
    return extract_pdf(file)["text"]


def extract_pdf(file):
    """{"text", "pages", "layout", "removed_lines", "two_column_pages"}."""
    reader = PdfReader(file)
    pages, two_column_pages = [], []
    for number, page in enumerate(reader.pages, 1):
        lines = None
        try:
            columns = _column_lines(page)
        except Exception:  # noqa: BLE001 - an unusual page falls back to plain reading
            columns = None
        if columns is not None:
            lines = columns
            two_column_pages.append(number)
        else:
            text = page.extract_text() or ""
            lines = text.split("\n")
        pages.append(lines)

    removed = _remove_repeated(pages)
    text = "\n".join("\n".join(lines) for lines in pages)
    text = re.sub(r"\n{3,}", "\n\n", text).strip("\n")
    if text:
        text += "\n"
    layout = "two_column" if two_column_pages and len(two_column_pages) == len(pages) else (
        "mixed" if two_column_pages else "one_column")
    return {"text": text, "pages": len(pages), "layout": layout, "removed_lines": removed,
            "two_column_pages": two_column_pages}


_GAP = re.compile(r" {3,}")


def _column_lines(page):
    """
    Lines read column by column if the page clearly has two columns, else
    None. Uses pypdf's layout text, where a second column starts after a
    wide run of spaces on most lines.
    """
    layout = page.extract_text(extraction_mode="layout") or ""
    rows = [line.rstrip() for line in layout.split("\n")]
    filled = [line for line in rows if line.strip()]
    if len(filled) < 8:
        return None
    margin = min(len(line) - len(line.lstrip()) for line in filled)

    split_rows, starts, right_texts, left_widths = [], [], [], []
    for line in rows:
        if not line.strip():
            split_rows.append(None)
            continue
        indent = len(line) - len(line.lstrip())
        if indent - margin >= 25:
            split_rows.append(("", line.strip()))
            starts.append(indent)
            right_texts.append(line.strip())
            continue
        gap = _GAP.search(line, indent)
        if gap:
            left, right = line[:gap.start()].strip(), line[gap.end():].strip()
            split_rows.append((left, right))
            starts.append(gap.end())
            right_texts.append(right)
            left_widths.append(gap.start() - margin)
        else:
            split_rows.append((line.strip(), ""))
            left_widths.append(len(line) - margin)

    both = sum(1 for row in split_rows if row and row[0] and row[1])
    if both < 3 or len(right_texts) < 5:
        return None
    # Right-aligned dates on a one-column page are not a second column.
    if sum(1 for text in right_texts if _DATE_ONLY.match(text)) > len(right_texts) * 0.5:
        return None
    # The left column must stay left of where the right one starts.
    narrowest_start = sorted(starts)[len(starts) // 10] - margin if starts else 0
    if left_widths and max(left_widths) > narrowest_start:
        return None

    left = [row[0] for row in split_rows if row and row[0]]
    right = [row[1] for row in split_rows if row and row[1]]
    left, right = _join_wrapped(left), _join_wrapped(right)
    # The main column (more text) first: it normally starts with the name.
    if sum(len(line) for line in left) > sum(len(line) for line in right):
        return left + [""] + right
    return right + [""] + left


def _join_wrapped(lines):
    """
    Join lines that were wrapped inside a narrow column: a line was wrapped
    when the next line's first word would not have fitted on it.
    """
    if not lines:
        return lines
    widest = max(len(line) for line in lines)
    out, last_raw = [], ""
    for line in lines:
        first_word = line.strip().split(" ")[0] if line.strip() else ""
        wrapped = (
            out
            and len(last_raw) + 1 + len(first_word) > widest
            and not last_raw.rstrip().endswith((".", ":", ";"))
            and not _BULLET.match(line)
            and not _looks_like_heading(line)
            and not _looks_like_heading(last_raw)
            and not _DATE_ONLY.match(line)
        )
        if wrapped:
            out[-1] = out[-1].rstrip() + " " + line.strip()
        else:
            out.append(line)
        last_raw = line
    return out


def _looks_like_heading(line):
    text = line.strip()
    return bool(text) and len(text) <= 40 and text.upper() == text and any(c.isalpha() for c in text) and "," not in text


def _remove_repeated(pages):
    """Remove page headers/footers repeated on several pages (keep the first page's top lines)."""
    removed = 0
    for lines in pages:
        keep = [line for line in lines if not _PAGE_MARK.match(line)]
        removed += len(lines) - len(keep)
        lines[:] = keep
    if len(pages) < 2:
        return removed

    def zone(lines):
        content = [i for i, line in enumerate(lines) if line.strip()]
        return set(content[:2] + content[-2:])

    def key(line):
        return re.sub(r"\d+", "#", re.sub(r"\s+", " ", line.strip().lower()))

    counts = {}
    for lines in pages:
        for k in {key(lines[i]) for i in zone(lines)}:
            counts[k] = counts.get(k, 0) + 1
    repeated = {k for k, count in counts.items() if count >= 2 and count * 2 >= len(pages) and k}
    if not repeated:
        return removed
    for number, lines in enumerate(pages):
        indexes = zone(lines)
        keep = []
        for i, line in enumerate(lines):
            first_page_top = number == 0 and i == min(indexes, default=-1)
            if i in indexes and key(line) in repeated and not first_page_top:
                removed += 1
                continue
            keep.append(line)
        lines[:] = keep
    return removed
