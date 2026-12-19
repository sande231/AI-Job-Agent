// Phase 2D.3: saved documents, versions and the cover letter editor.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { countsText, findDocument, isDirty, outdatedText, versionSourceLabel, wordCount } from "./materials.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};
// Is the button with this label disabled?
const disabledButton = (html, label) =>
  [...html.matchAll(/<button([^>]*)>(.*?)<\/button>/gs)].some(([, attrs, inner]) => inner.replace(/<[^>]+>/g, "") === label && attrs.includes('disabled=""'));

const LETTER = {
  id: 7, application_id: 3, doc_type: "cover_letter", slot: "", title: "Cover letter", review_state: "draft",
  current_version: 2, revision: 3, version_count: 2, updated_at: "2026-12-16T10:00:00+00:00",
  current: { version: 2, content: "Dear team,\n\nMy letter.", source: "ai", restored_from: null, outdated_reasons: [] },
};
const materials = (documents = [LETTER], extra = {}) => ({ status: "ready", documents, editable: true, error: "", reload: noop, create: noop, update: noop, restore: noop, remove: noop, getDocument: noop, generateCoverLetter: noop, ...extra });

test("counts, sources, outdated reasons, dirty state", () => {
  assert.equal(wordCount("  one two\nthree  "), 3);
  assert.equal(wordCount(""), 0);
  assert.equal(countsText("one"), "1 word · 3 characters");
  assert.equal(versionSourceLabel({ source: "ai" }), "AI draft");
  assert.equal(versionSourceLabel({ source: "user" }), "Your edit");
  assert.equal(versionSourceLabel({ source: "restored", restored_from: 2 }), "Restored from version 2");
  assert.equal(outdatedText([]), "");
  assert.match(outdatedText(["profile"]), /your profile has changed/);
  assert.match(outdatedText(["profile", "job"]), /your profile and this job's details have changed.*nothing was changed automatically/);
  assert.equal(isDirty(null, "a"), false);
  assert.equal(isDirty({ text: "a" }, "a"), false);
  assert.equal(isDirty({ text: "b" }, "a"), true);
  assert.equal(findDocument([LETTER], "cover_letter"), LETTER);
  assert.equal(findDocument([LETTER], "answer", "why_this_role"), null);
});

test("only an explicit, confirmed button calls the AI; loading never does", () => {
  const hook = code("useMaterials.js");
  assert.equal((hook.match(/generate-cover-letter/g) || []).length, 1);
  // Phase 3G.1: with the confirmation dialog's consent key.
  assert.match(hook, /const generateCoverLetter = async \(expectedRevision, consent\) =>/);
  assert.match(hook, /withConsent\(`\$\{base\}\/generate-cover-letter\?confirm=true`, consent\)/);
  const effect = hook.slice(hook.indexOf("const load"), hook.indexOf("useEffect(() => load(), [load]);"));
  assert.doesNotMatch(effect, /generate|method:/);
  const section = code("components/preparation/CoverLetterSection.jsx");
  // The generate button only opens the confirmation; the dialog's confirm generates.
  assert.match(section, /onClick=\{\(\) => setDialog\(\{ type: "generate" \}\)\}/);
  assert.match(section, /preview=\{\{ feature: AI_FEATURES\.COVER_LETTER, application_id: materials\.applicationId \}\}\s+confirmLabel=\{letter \? "Regenerate" : "Generate draft"\}\s+onConfirm=\{generate\}/);
  assert.equal((section.match(/materials\.generateCoverLetter\(/g) || []).length, 1);
  for (const file of ["useMaterials.js", "materials.js", "components/preparation/CoverLetterSection.jsx", "components/preparation/VersionHistory.jsx"]) {
    assert.doesNotMatch(code(file), /localStorage|sessionStorage|indexedDB|writePref/, file);
  }
});

test("saves send the revision the edit started from; a failure keeps the text", () => {
  const section = code("components/preparation/CoverLetterSection.jsx");
  assert.match(section, /const baseRevision = \(\) => draft\?\.revision \?\? letter\?\.revision;/);
  assert.match(section, /expected_revision: baseRevision\(\), content: text, new_version: newVersion/);
  // onDraftChange(null) (clearing the editor's text) only after a successful save / generation.
  const generate = section.slice(section.indexOf("const generate = async"), section.indexOf("const setReview"));
  assert.ok(generate.indexOf("await materials.generateCoverLetter") < generate.indexOf("onDraftChange(null)"));
  assert.match(section, /unsaved changes are first saved as their own version/);
});

test("editor: saved letter, AI draft notice, counts, actions, history", async () => {
  const Section = await compileComponent(here("components/preparation/CoverLetterSection.jsx"));
  const html = renderToHtml(Section, { materials: materials(), draft: null, onDraftChange: noop, editable: true, hasResume: true, onEditProfile: noop });
  assert.match(html, /Draft - needs your review/);
  assert.match(html, /Version 2 · AI draft · Last saved/);
  assert.match(html, /AI draft: check every sentence/);
  assert.match(html, /<label for="([^"]+)" class="prep-editor-label">Cover letter text<\/label><textarea id="\1"/);
  assert.match(html, /4 words · 22 characters/);
  for (const label of ["Save draft", "Save as new version", "Mark as reviewed", "Regenerate", "Version history", "2 versions", "uses AI credits and asks first"]) {
    assert.ok(html.includes(label), label);
  }
  assert.doesNotMatch(html, /Unsaved changes/);
  assert.ok(disabledButton(html, "Save draft"), "nothing to save yet");
});

test("editor: unsaved text is shown and marked", async () => {
  const Section = await compileComponent(here("components/preparation/CoverLetterSection.jsx"));
  const html = renderToHtml(Section, { materials: materials(), draft: { text: "Dear team, edited.", revision: 3 }, onDraftChange: noop, editable: true, hasResume: true, onEditProfile: noop });
  assert.match(html, /Unsaved changes/);
  assert.match(html, />Dear team, edited\.<\/textarea>/);
  assert.match(html, /Discard changes/);
  assert.doesNotMatch(html, /Mark as reviewed/, "save before changing the review state");
  assert.doesNotMatch(html, /AI draft: check every sentence/);
});

test("editor: empty state, outdated warning, read-only, load error", async () => {
  const Section = await compileComponent(here("components/preparation/CoverLetterSection.jsx"));
  const empty = renderToHtml(Section, { materials: materials([]), draft: null, onDraftChange: noop, editable: true, hasResume: false, onEditProfile: noop });
  assert.match(empty, /No cover letter saved yet/);
  assert.match(empty, /Write my own/);
  assert.match(empty, /Generating needs a resume in your profile/);
  assert.ok(disabledButton(empty, "Generate draft"), "no resume: cannot generate");

  const old = { ...LETTER, current: { ...LETTER.current, outdated_reasons: ["job"] } };
  assert.match(renderToHtml(Section, { materials: materials([old]), draft: null, onDraftChange: noop, editable: true, hasResume: true }), /this job&#x27;s details have changed/);

  const readOnly = renderToHtml(Section, { materials: materials(), draft: null, onDraftChange: noop, editable: false, hasResume: true });
  assert.match(readOnly, /<textarea[^>]*readOnly=""/i);
  assert.doesNotMatch(readOnly, /Save draft|Regenerate|Generate draft|Mark as reviewed/);
  assert.match(readOnly, /Version history/);
  assert.match(renderToHtml(Section, { materials: materials([]), draft: null, onDraftChange: noop, editable: false, hasResume: true }), /No cover letter was saved for this application/);

  const failed = renderToHtml(Section, { materials: materials([], { status: "error", error: "Backend offline" }), draft: null, onDraftChange: noop, editable: true, hasResume: true });
  assert.match(failed, /Saved documents could not be loaded: Backend offline/);
});

test("workspace keeps editor text in memory and warns before leaving", () => {
  const page = code("pages/PreparationPage.jsx");
  assert.match(page, /const \[letterDraft, setLetterDraft\] = useState\(null\);/);
  assert.match(page, /const unsaved = letterDirty \|\| answersUnsaved;/);
  assert.match(page, /registerUnsaved\(`preparation-\$\{applicationId\}`, \(\) => unsaved\)/);
});
