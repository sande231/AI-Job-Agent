// Exporting saved application documents (Phase 2D). Free and local: the
// file is made in the browser. Only stored, non-sensitive documents can
// be exported - private answers are never documents, so they can never
// end up in an export.

const UNSAFE = /[^a-z0-9]+/g;

export function safeFileName(parts, extension) {
  const base = parts
    .filter(Boolean)
    .map((part) => String(part).toLowerCase().replace(UNSAFE, "-").replace(/^-+|-+$/g, ""))
    .filter(Boolean)
    .join("-")
    .slice(0, 80)
    .replace(/-+$/g, "");
  return `${base || "document"}.${extension}`;
}

export function documentFileName(doc, application, extension = "txt") {
  return safeFileName([application?.company, application?.title, doc?.slot || doc?.doc_type, doc ? `v${doc.current_version}` : ""], extension);
}

// Plain text with Windows-friendly line endings and a final newline.
export function plainText(content) {
  return `${String(content ?? "").replace(/\r?\n/g, "\r\n").replace(/\s+$/, "")}\r\n`;
}

// Starts a download of the given content (a Blob) in the browser.
export function downloadBlob(fileName, blob, doc = globalThis.document, url = globalThis.URL) {
  const href = url.createObjectURL(blob);
  const link = doc.createElement("a");
  link.href = href;
  link.download = fileName;
  link.rel = "noopener";
  link.style.display = "none";
  doc.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => url.revokeObjectURL(href), 1000);
}

export function downloadText(fileName, content, doc, url) {
  downloadBlob(fileName, new Blob([plainText(content)], { type: "text/plain;charset=utf-8" }), doc, url);
}

// ---------------------------------------------------------------- cover letters
// Business-letter layout: sender block, date, employer, then the letter.
// The sender block uses the personal information shown in the workspace
// (profile values, or this application's temporary edits). Nothing from
// the private questions is ever part of a letter.

const LONG_DATE = { month: "long", day: "numeric", year: "numeric" };

export function letterParts({ content, contact = {}, company = "", date = new Date() }) {
  const header = [];
  if (contact.name) header.push({ text: contact.name, bold: true });
  const line1 = [contact.location, contact.email, contact.phone].filter(Boolean).join(" · ");
  if (line1) header.push({ text: line1 });
  const line2 = [contact.linkedin_url, contact.github_url, contact.portfolio_url].filter(Boolean).join(" · ");
  if (line2) header.push({ text: line2 });

  const paragraphs = String(content ?? "")
    .replace(/\r\n?/g, "\n")
    .trim()
    .split(/\n\s*\n/)
    .map((block) => block.split("\n").map((line) => line.trimEnd()))
    .filter((lines) => lines.some((line) => line.trim()));

  return {
    header,
    date: date.toLocaleDateString("en-US", LONG_DATE),
    recipient: company ? [company] : [],
    paragraphs,
  };
}

// --- a minimal, dependency-free .docx writer (stored zip + WordprocessingML)

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

export function crc32(bytes) {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

// A zip archive with the files stored uncompressed (valid for .docx).
export function zipStored(files) {
  const encoder = new TextEncoder();
  const entries = files.map(({ name, data }) => {
    const nameBytes = encoder.encode(name);
    const bytes = typeof data === "string" ? encoder.encode(data) : data;
    return { nameBytes, bytes, crc: crc32(bytes) };
  });
  const DOS_DATE = (0 << 9) | (1 << 5) | 1; // 1980-01-01, fixed: same input, same file
  const parts = [];
  const central = [];
  let offset = 0;

  for (const entry of entries) {
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true);
    local.setUint16(4, 20, true);
    local.setUint16(6, 0x0800, true); // UTF-8 names
    local.setUint16(8, 0, true); // stored
    local.setUint16(10, 0, true);
    local.setUint16(12, DOS_DATE, true);
    local.setUint32(14, entry.crc, true);
    local.setUint32(18, entry.bytes.length, true);
    local.setUint32(22, entry.bytes.length, true);
    local.setUint16(26, entry.nameBytes.length, true);
    local.setUint16(28, 0, true);
    parts.push(new Uint8Array(local.buffer), entry.nameBytes, entry.bytes);

    const record = new DataView(new ArrayBuffer(46));
    record.setUint32(0, 0x02014b50, true);
    record.setUint16(4, 20, true);
    record.setUint16(6, 20, true);
    record.setUint16(8, 0x0800, true);
    record.setUint16(10, 0, true);
    record.setUint16(12, 0, true);
    record.setUint16(14, DOS_DATE, true);
    record.setUint32(16, entry.crc, true);
    record.setUint32(20, entry.bytes.length, true);
    record.setUint32(24, entry.bytes.length, true);
    record.setUint16(28, entry.nameBytes.length, true);
    record.setUint32(42, offset, true);
    central.push(new Uint8Array(record.buffer), entry.nameBytes);

    offset += 30 + entry.nameBytes.length + entry.bytes.length;
  }

  const centralSize = central.reduce((sum, part) => sum + part.length, 0);
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, entries.length, true);
  end.setUint16(10, entries.length, true);
  end.setUint32(12, centralSize, true);
  end.setUint32(16, offset, true);

  const all = [...parts, ...central, new Uint8Array(end.buffer)];
  const out = new Uint8Array(all.reduce((sum, part) => sum + part.length, 0));
  let position = 0;
  for (const part of all) {
    out.set(part, position);
    position += part.length;
  }
  return out;
}

// Characters XML 1.0 allows: tab, newline, carriage return, U+0020 to
// U+FFFD except lone surrogates, and everything above U+FFFF.
function xmlAllowed(char) {
  const code = char.codePointAt(0);
  if (code === 0x09 || code === 0x0a || code === 0x0d) return true;
  if (code >= 0xd800 && code <= 0xdfff) return false;
  return (code >= 0x20 && code <= 0xfffd) || code >= 0x10000;
}

// XML text: escaped, and without characters XML does not allow.
export function xmlText(value) {
  return Array.from(String(value ?? ""))
    .filter(xmlAllowed)
    .join("")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function docxParagraph(lines, { bold = false, after = 0 } = {}) {
  const run = lines
    .map((line, index) => `${index ? "<w:br/>" : ""}<w:t xml:space="preserve">${xmlText(line)}</w:t>`)
    .join("");
  return `<w:p><w:pPr><w:spacing w:after="${after}"/></w:pPr><w:r>${bold ? "<w:rPr><w:b/></w:rPr>" : ""}${run}</w:r></w:p>`;
}

export function letterDocumentXml(parts) {
  const body = [];
  parts.header.forEach((line, index) => body.push(docxParagraph([line.text], { bold: line.bold, after: index === parts.header.length - 1 ? 240 : 0 })));
  body.push(docxParagraph([parts.date], { after: 240 }));
  if (parts.recipient.length) body.push(docxParagraph(parts.recipient, { after: 240 }));
  parts.paragraphs.forEach((lines) => body.push(docxParagraph(lines, { after: 200 })));
  return (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' +
    body.join("") +
    '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>' +
    "</w:body></w:document>"
  );
}

const DOCX_FILES = {
  "[Content_Types].xml":
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
  "_rels/.rels":
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
  "word/_rels/document.xml.rels":
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
  "word/styles.xml":
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>',
};

export function letterDocxBytes(parts) {
  return zipStored([
    { name: "[Content_Types].xml", data: DOCX_FILES["[Content_Types].xml"] },
    { name: "_rels/.rels", data: DOCX_FILES["_rels/.rels"] },
    { name: "word/document.xml", data: letterDocumentXml(parts) },
    { name: "word/_rels/document.xml.rels", data: DOCX_FILES["word/_rels/document.xml.rels"] },
    { name: "word/styles.xml", data: DOCX_FILES["word/styles.xml"] },
  ]);
}

export const DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

export function downloadLetterDocx(fileName, parts, doc, url) {
  downloadBlob(fileName, new Blob([letterDocxBytes(parts)], { type: DOCX_TYPE }), doc, url);
}

// --- print / save as PDF: the browser's own print dialog, showing only
// the letter (built with textContent - never HTML from the letter).
export const PRINT_ROOT_ID = "prep-print-root";

export function buildPrintRoot(parts, doc = globalThis.document) {
  doc.getElementById(PRINT_ROOT_ID)?.remove();
  const root = doc.createElement("div");
  root.id = PRINT_ROOT_ID;
  const add = (tag, className, lines) => {
    const element = doc.createElement(tag);
    if (className) element.className = className;
    lines.forEach((line, index) => {
      if (index) element.appendChild(doc.createElement("br"));
      element.appendChild(doc.createTextNode(line));
    });
    root.appendChild(element);
    return element;
  };
  if (parts.header.length) {
    const header = doc.createElement("div");
    header.className = "print-letter-sender";
    parts.header.forEach((line) => {
      const p = doc.createElement("p");
      if (line.bold) p.className = "is-name";
      p.appendChild(doc.createTextNode(line.text));
      header.appendChild(p);
    });
    root.appendChild(header);
  }
  add("p", "print-letter-date", [parts.date]);
  if (parts.recipient.length) add("p", "print-letter-recipient", parts.recipient);
  parts.paragraphs.forEach((lines) => add("p", "print-letter-paragraph", lines));
  doc.body.appendChild(root);
  return root;
}

export function printLetter(parts, win = globalThis.window) {
  const doc = win.document;
  buildPrintRoot(parts, doc);
  doc.documentElement.classList.add("printing-letter");
  const cleanup = () => {
    doc.documentElement.classList.remove("printing-letter");
    doc.getElementById(PRINT_ROOT_ID)?.remove();
    win.removeEventListener("afterprint", cleanup);
  };
  win.addEventListener("afterprint", cleanup);
  win.print();
}
