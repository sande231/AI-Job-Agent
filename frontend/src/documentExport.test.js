// Phase 2D.6: cover letter export (Word .docx, print / Save as PDF).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { PRINT_ROOT_ID, buildPrintRoot, crc32, letterDocxBytes, letterParts, xmlText, zipStored } from "./documentExport.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");

const CONTACT = { name: "Alex Example", email: "alex@example.org", phone: "(555) 010-0199", location: "Baltimore, MD", linkedin_url: "", github_url: "github.com/alex-example", portfolio_url: "" };
const LETTER = "Dear hiring team,\n\nI build data pipelines & tests <fast>.\nSecond line.\n\nSincerely,\nAlex Example";

// Reads a stored zip: {name: text}, checking every CRC.
function unzip(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const files = {};
  let offset = 0;
  while (view.getUint32(offset, true) === 0x04034b50) {
    assert.equal(view.getUint16(offset + 8, true), 0, "stored");
    const crc = view.getUint32(offset + 14, true);
    const size = view.getUint32(offset + 18, true);
    const nameLength = view.getUint16(offset + 26, true);
    const name = new TextDecoder().decode(bytes.subarray(offset + 30, offset + 30 + nameLength));
    const data = bytes.subarray(offset + 30 + nameLength, offset + 30 + nameLength + size);
    assert.equal(crc32(data), crc, `CRC of ${name}`);
    files[name] = new TextDecoder().decode(data);
    offset += 30 + nameLength + size;
  }
  assert.equal(view.getUint32(bytes.length - 22, true), 0x06054b50, "end of central directory");
  assert.equal(view.getUint16(bytes.length - 22 + 10, true), Object.keys(files).length);
  return files;
}

test("CRC-32 matches the standard check value", () => {
  assert.equal(crc32(new TextEncoder().encode("123456789")), 0xcbf43926);
  assert.equal(crc32(new Uint8Array()), 0);
});

test("business-letter parts: sender block, date, employer, paragraphs with line breaks", () => {
  const parts = letterParts({ content: LETTER, contact: CONTACT, company: "Sample Health Data", date: new Date(2026, 11, 16) });
  assert.deepEqual(parts.header, [
    { text: "Alex Example", bold: true },
    { text: "Baltimore, MD · alex@example.org · (555) 010-0199" },
    { text: "github.com/alex-example" },
  ]);
  assert.equal(parts.date, "December 16, 2026");
  assert.deepEqual(parts.recipient, ["Sample Health Data"]);
  assert.deepEqual(parts.paragraphs, [["Dear hiring team,"], ["I build data pipelines & tests <fast>.", "Second line."], ["Sincerely,", "Alex Example"]]);
  const bare = letterParts({ content: "Hi", contact: {}, company: "" });
  assert.deepEqual(bare.header, [], "missing details are left out, never invented");
  assert.deepEqual(bare.recipient, []);
});

test("the .docx is a valid package with the letter text, escaped", () => {
  const parts = letterParts({ content: LETTER, contact: CONTACT, company: "Sample Health Data", date: new Date(2026, 11, 16) });
  const files = unzip(letterDocxBytes(parts));
  assert.deepEqual(Object.keys(files), ["[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/_rels/document.xml.rels", "word/styles.xml"]);
  const xml = files["word/document.xml"];
  assert.match(xml, /^<\?xml version="1.0" encoding="UTF-8" standalone="yes"\?><w:document /);
  assert.match(xml, /<w:rPr><w:b\/><\/w:rPr><w:t xml:space="preserve">Alex Example<\/w:t>/);
  assert.match(xml, /I build data pipelines &amp; tests &lt;fast&gt;\.<\/w:t><w:br\/><w:t xml:space="preserve">Second line\./);
  assert.match(xml, /December 16, 2026/);
  assert.match(xml, /<w:pgSz w:w="12240" w:h="15840"\/>/, "US Letter, 1-inch margins");
  assert.equal((xml.match(/<w:p>/g) || []).length, (xml.match(/<\/w:p>/g) || []).length);
  // Same input, same bytes (fixed timestamps).
  assert.deepEqual(letterDocxBytes(parts), letterDocxBytes(parts));
  assert.match(files["word/styles.xml"], /Calibri/);
});

test("XML text drops characters XML forbids, keeps emoji and accents", () => {
  assert.equal(xmlText("a\u0000b\u0007c\td\ne"), "abc\td\ne");
  assert.equal(xmlText("José 🚀 \"q\""), "José 🚀 &quot;q&quot;");
  assert.equal(xmlText("\uD800x"), "x", "lone surrogate removed");
  assert.equal(zipStored([{ name: "a.txt", data: "x" }]).length, 30 + 5 + 1 + 46 + 5 + 22);
});

test("print view is built with text nodes only (no HTML from the letter)", () => {
  const made = [];
  const node = (tag) => ({ tag, children: [], className: "", appendChild(child) { this.children.push(child); return child; }, remove() { this.removed = true; } });
  const fakeDoc = {
    body: node("body"),
    getElementById: () => null,
    createElement: (tag) => { const el = node(tag); made.push(el); return el; },
    createTextNode: (text) => ({ text }),
  };
  const parts = letterParts({ content: "<img src=x onerror=alert(1)>\n\nBye", contact: CONTACT, company: "Co" });
  const root = buildPrintRoot(parts, fakeDoc);
  assert.equal(root.id, PRINT_ROOT_ID);
  const texts = JSON.stringify(root);
  assert.match(texts, /"text":"<img src=x onerror=alert\(1\)>"/);
  assert.doesNotMatch(code("documentExport.js"), /innerHTML|outerHTML|insertAdjacentHTML|document\.write/);
});

test("exports are local and only for saved cover letters; private answers are not reachable", () => {
  const buttons = code("components/preparation/LetterExportButtons.jsx");
  assert.doesNotMatch(buttons, /api|fetch|private/i);
  const page = code("pages/PreparationPage.jsx");
  assert.match(page, /if \(doc\?\.doc_type !== "cover_letter"\) return null;/);
  assert.match(page, /personalRows\(data\.profile, overrides\)/);
  const exportSection = page.slice(page.indexOf("const renderLetterExport"), page.indexOf("const markApplied"));
  assert.doesNotMatch(exportSection, /private/i);
  assert.match(code("components/preparation/CoverLetterSection.jsx"), /renderExport\(letter, dirty \? "Save your changes first: exports use the saved version\." : ""\)/);
});

test("exports ask first when [placeholders] are left in the text", async () => {
  const { readFileSync } = await import("node:fs");
  const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
  for (const file of ["./components/preparation/LetterExportButtons.jsx", "./components/preparation/DocumentsSection.jsx"]) {
    const source = read(file);
    assert.match(source, /unresolvedPlaceholders\(/, file);
    assert.match(source, /still has placeholders/, file);
    assert.match(source, /Go back and edit/, file);
  }
});
