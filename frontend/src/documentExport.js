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
