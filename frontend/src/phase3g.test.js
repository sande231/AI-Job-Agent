// Phase 3G: no unintended AI spending (every paid call carries an explicit
// confirmation, the insight dialog's consent key, credit notes beside the
// buttons that spend), and the match display and copy fixes. Synthetic
// data only; nothing here calls the backend.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { INSIGHT_CONSENT, insightErrorText } from "./careerInsights.js";
import { compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const insights = JSON.parse(read("./testing/fixtures/insights_3f.json"));
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");

const InsightsModule = await compileModule(here("./components/discover/CareerInsights.jsx"));
const Insights = InsightsModule.default;

function sourceFiles(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      if (name !== "testing") out.push(...sourceFiles(path));
    } else if (/\.(js|jsx)$/.test(name) && !/\.test\.js$/.test(name)) {
      out.push(path);
    }
  }
  return out;
}

const PAID = /(generate-materials|form-assistance|generate-cover-letter|interview-questions\/generate|thank-you\/generate|summary\/suggest|career-insights\?|\/reanalyze|\/ai-match)/;

test("3G: every paid request in the app carries an explicit confirmation", () => {
  const calls = [];
  for (const file of sourceFiles(here("."))) {
    for (const line of readFileSync(file, "utf8").split("\n")) {
      if (/api(Request)?\(/.test(line) && PAID.test(line)) calls.push({ file, line });
    }
  }
  // Drawer, form answers, cover letter, practice questions, thank-you note, summary, insights.
  assert.ok(calls.length >= 7, `found ${calls.length}`);
  for (const { file, line } of calls) {
    assert.match(line, /confirm=true|confirm: true/, `${file}: ${line.trim()}`);
  }
  // The deprecated endpoints are never called by a page.
  for (const file of sourceFiles(here("."))) {
    assert.doesNotMatch(readFileSync(file, "utf8"), /\/reanalyze`|\/ai-match/, file);
  }
});

test("3G: insights are sent with the dialog's consent key; a changed payload reopens the dialog", () => {
  const component = read("./components/discover/CareerInsights.jsx");
  assert.match(component, /consent=\$\{key\}/);
  assert.match(component, /view\?\.request\?\.consent_key/);
  assert.match(component, /error\?\.code === "consent_outdated" && error\?\.details\?\.\[0\]\?\.request/);
  assert.match(component, /setConsentChanged\(true\);\n\s+setConfirming\(kind\);/);
  assert.ok(insights.none.request.consent_key, "the server sends a consent key with the description");
  const html = text(renderToHtml(InsightsModule.ConsentLists, { request: insights.none.request, changed: true }));
  assert.match(html, /What would be sent changed since you opened this/);
  assert.match(insightErrorText({ code: "consent_outdated" }), /Nothing was sent/);
  assert.match(insightErrorText({ code: "insight_not_saved_changed" }), /not saved\. The request may still count as used/);
});

test("3G: the consent text is short and makes no absolute promise about AI accuracy", () => {
  const all = Object.values(INSIGHT_CONSENT).join(" ");
  assert.doesNotMatch(all, /every suggestion is checked|always accurate|guarantee|never wrong/i);
  assert.match(INSIGHT_CONSENT.checked, /AI text can be wrong/);
  assert.ok(insights.none.request.sent.length <= 4, "sent list kept short");
  assert.ok(insights.none.request.never_sent.length <= 6, "never-sent list kept short");
});

test("3G: the credit note sits beside Generate and Regenerate; Remove says it is free", () => {
  const none = text(renderToHtml(Insights, { jobId: 1, initialView: insights.none }));
  assert.match(none, /Get AI career insights Uses AI credits One request, only after you confirm\./);
  const available = text(renderToHtml(Insights, { jobId: 1, initialView: insights.available }));
  assert.match(available, /Regenerate Uses AI credits One request, only after you confirm\. Remove Free - no AI request\./);
});
