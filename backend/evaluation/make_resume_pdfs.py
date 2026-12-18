"""
Phase 3D: synthetic resume PDFs, generated locally with pypdf (no other
library, no network). The PDFs are written to dataset/pdfs_phase3d/ and
listed in dataset/pdfs_phase3d.json; ground_truth/pdf_outcomes_phase3d.json
says what reading each one should give.

    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.make_resume_pdfs

Layouts (each one a realistic way a resume PDF is built):
- one_column: one text line per PDF line.
- two_column: a narrow left column (skills, education, languages) and a
  wide right column, drawn ROW BY ROW (left then right on each line), as
  table-based templates do. Long lines are wrapped.
- multi_page: two pages, each with the same header and footer lines.
- bullets: every record line starts with a bullet.
- unusual_spacing: spaced-out headings ("E D U C A T I O N") and runs of
  spaces.
- missing_headings: the section headings removed.
- empty: a blank page; image_only: a page that is one image (a scan);
  corrupted: a PDF cut short.
"""

import io
import json
import textwrap
import zlib
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
    StreamObject,
)

from evaluation import dataset

HERE = Path(__file__).resolve().parent
OUT = HERE / "dataset" / "pdfs_phase3d"

# (file name, resume id, layout). Dev and held-out resumes are never mixed.
PLAN = {
    "dev": [
        ("R01_one_column.pdf", "R01", "one_column"),
        ("R08_two_column.pdf", "R08", "two_column"),
        ("R06_multi_page.pdf", "R06", "multi_page"),
        ("R07_bullets.pdf", "R07", "bullets"),
        ("R10_unusual_spacing.pdf", "R10", "unusual_spacing"),
        ("R11_missing_headings.pdf", "R11", "missing_headings"),
        ("dev_empty.pdf", None, "empty"),
        ("dev_image_only.pdf", None, "image_only"),
        ("dev_corrupted.pdf", None, "corrupted"),
    ],
    "heldout": [
        ("T05_one_column.pdf", "T05", "one_column"),
        ("T01_two_column.pdf", "T01", "two_column"),
        ("T02_multi_page.pdf", "T02", "multi_page"),
        ("T12_bullets.pdf", "T12", "bullets"),
        ("T09_unusual_spacing.pdf", "T09", "unusual_spacing"),
        ("T03_missing_headings.pdf", "T03", "missing_headings"),
        ("heldout_empty.pdf", None, "empty"),
        ("heldout_image_only.pdf", None, "image_only"),
        ("heldout_corrupted.pdf", None, "corrupted"),
    ],
}

SIDEBAR_KINDS = ("SKILL", "EDUCATION", "ACADEMIC", "LANGUAGE", "CORE SKILLS")


def _escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _encode(text):
    # WinAnsiEncoding covers the en dash, bullet, accents and ü used here.
    return text.encode("cp1252", errors="replace")


class _Doc:
    def __init__(self):
        self.writer = PdfWriter()
        self.font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        })

    def page(self, items, image=None):
        """items: [(x, y, text)] drawn in this order."""
        page = self.writer.add_blank_page(width=612, height=792)
        resources = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): self.font})})
        body = b""
        if items:
            parts = [b"BT /F1 9 Tf"]
            for x, y, text in items:
                parts.append(b"1 0 0 1 %d %d Tm (" % (x, y) + _encode(_escape(text)) + b") Tj")
            parts.append(b"ET")
            body = b"\n".join(parts)
        if image is not None:
            resources[NameObject("/XObject")] = DictionaryObject({NameObject("/Im1"): self.writer._add_object(image)})
            body += b"\nq 500 0 0 700 56 46 cm /Im1 Do Q"
        page[NameObject("/Resources")] = resources
        stream = DecodedStreamObject()
        stream.set_data(body)
        page[NameObject("/Contents")] = self.writer._add_object(stream)

    def bytes(self):
        buffer = io.BytesIO()
        self.writer.write(buffer)
        return buffer.getvalue()


def _lines(text):
    return text.splitlines()


def _is_heading(line, headings):
    return line.strip() in headings


def one_column(text, headings):
    doc = _Doc()
    y, items = 760, []
    for line in _lines(text):
        if y < 40:
            doc.page(items)
            y, items = 760, []
        if line.strip():
            items.append((40, y, line))
        y -= 12
    doc.page(items)
    return doc.bytes()


def two_column(text, headings):
    """Sidebar sections on the left, the rest on the right; drawn row by row."""
    left, right, current = [], [], None
    lines = _lines(text)
    right.append(lines[0])
    for line in lines[1:]:
        if _is_heading(line, headings):
            current = left if line.strip().upper().startswith(SIDEBAR_KINDS) else right
        target = current if current is not None else right
        width = 34 if target is left else 72
        wrapped = textwrap.wrap(line, width) or [""]
        target.extend(wrapped)
    doc = _Doc()
    items = []
    for row in range(max(len(left), len(right))):
        y = 760 - row * 12
        if row < len(left) and left[row].strip():
            items.append((40, y, left[row]))
        if row < len(right) and right[row].strip():
            items.append((230, y, right[row]))
    doc.page(items)
    return doc.bytes()


def multi_page(text, headings, rid):
    lines = _lines(text)
    half = len(lines) // 2
    pages = [lines[:half], lines[half:]]
    doc = _Doc()
    for number, chunk in enumerate(pages, 1):
        items = [(40, 772, f"Synthetic Candidate {rid} · Resume")]
        y = 750
        for line in chunk:
            if line.strip():
                items.append((40, y, line))
            y -= 12
        items.append((280, 24, f"Page {number} of {len(pages)}"))
        doc.page(items)
    return doc.bytes()


def bullets(text, headings):
    out = []
    for line in _lines(text):
        stripped = line.strip()
        if stripped.startswith(("- ", "• ", "* ", "– ")):
            out.append("• " + stripped[2:])
        else:
            out.append(line)
    return one_column("\n".join(out), headings)


def unusual_spacing(text, headings):
    out = []
    for line in _lines(text):
        if _is_heading(line, headings):
            out.append(" ".join(line.strip().upper()))
        else:
            out.append(line.replace(", ", ",   ").replace(" – ", "  –  "))
    return one_column("\n".join(out), headings)


def missing_headings(text, headings):
    return one_column("\n".join(line for line in _lines(text) if not _is_heading(line, headings)), headings)


def empty():
    doc = _Doc()
    doc.page([])
    return doc.bytes()


def image_only():
    """A grey 'scanned page': an image with no text layer."""
    width, height = 60, 84
    pixels = bytes((200 if (x // 6 + y // 4) % 2 else 235) for y in range(height) for x in range(width))
    image = StreamObject()
    image[NameObject("/Type")] = NameObject("/XObject")
    image[NameObject("/Subtype")] = NameObject("/Image")
    image[NameObject("/Width")] = NumberObject(width)
    image[NameObject("/Height")] = NumberObject(height)
    image[NameObject("/ColorSpace")] = NameObject("/DeviceGray")
    image[NameObject("/BitsPerComponent")] = NumberObject(8)
    image[NameObject("/Filter")] = ArrayObject([NameObject("/FlateDecode")])
    image._data = zlib.compress(pixels)
    doc = _Doc()
    doc.page([], image=image)
    return doc.bytes()


def corrupted(source):
    # A real PDF header, then the file cut off in the middle.
    return source[: len(source) // 3]


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"_about": "Phase 3D synthetic resume PDFs, generated by evaluation/make_resume_pdfs.py.", "pdfs": {}}
    outcomes = {"_about": "What reading each Phase 3D PDF should give (text: compare with that resume's labels).",
                "outcomes": {}}
    labels = {split: dataset.resume_labels_phase3d(split) for split in PLAN}

    for split, plan in PLAN.items():
        resumes = {r["id"]: r for r in dataset.resumes_phase3d(split)}
        manifest["pdfs"][split] = []
        for name, rid, layout in plan:
            headings = {s["heading"] for s in labels[split][rid]["sections"]} if rid else set()
            text = resumes[rid]["text"] if rid else ""
            if layout == "empty":
                data = empty()
            elif layout == "image_only":
                data = image_only()
            elif layout == "corrupted":
                data = corrupted(one_column(resumes[plan[0][1]]["text"], set()))
            elif layout == "multi_page":
                data = multi_page(text, headings, rid)
            else:
                data = globals()[layout](text, headings)
            (OUT / name).write_bytes(data)
            manifest["pdfs"][split].append({"file": name, "layout": layout})
            outcomes["outcomes"][name] = (
                {"result": "text", "resume": rid, "split": split}
                if rid else {"result": {"empty": "no_text", "image_only": "no_text", "corrupted": "unreadable"}[layout]}
            )

    (HERE / "dataset" / "pdfs_phase3d.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    (HERE / "ground_truth" / "pdf_outcomes_phase3d.json").write_text(json.dumps(outcomes, indent=1) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    result = build()
    print({split: len(items) for split, items in result["pdfs"].items()})
