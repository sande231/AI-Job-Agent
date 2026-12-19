// Phase 3G.1: one confirmation flow and one privacy rule for every AI
// writing feature. Synthetic data only; nothing here calls the backend.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { AI_FEATURES, aiRequestSummary, isConsentOutdated, requestFromError, withConsent } from "./aiRequest.js";
import { leftOutSkillsText, outdatedText } from "./materials.js";
import { PRIVACY_FACTS } from "./profileWorkspace.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const noop = () => {};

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

const REQUEST = {
  feature: "cover_letter",
  consent_key: "abc123",
  requests: 1,
  retried_automatically: false,
  sent: ["Your resume text and profile facts, without your name, contact details, location or links", "This job's title, company and description"],
  never_sent: ["Your name, email, phone, location and profile links", "Skills you left out of matching and evidence you marked Ignore"],
  privacy: { skills_left_out: 2, items_ignored: 1, text: "Taken out before sending: 2 skills you left out and 1 evidence item you marked Ignore. The AI is not told what was taken out." },
  storage: "Saved as a new version of this application's cover letter.",
};

test("3G.1: the consent key goes on the request's own query string", () => {
  assert.equal(withConsent("/applications/3/form-assistance?confirm=true", "k 1"), "/applications/3/form-assistance?confirm=true&consent=k%201");
  assert.equal(withConsent("/x", "k"), "/x?consent=k");
  assert.equal(withConsent("/x?confirm=true", ""), "/x?confirm=true", "no key, no parameter - the server then refuses and nothing is sent");
  assert.equal(isConsentOutdated({ code: "consent_outdated" }), true);
  assert.deepEqual(requestFromError({ details: [{ request: REQUEST }] }), REQUEST);
  assert.equal(requestFromError({ details: [] }), null);
  assert.deepEqual(Object.values(AI_FEATURES).sort(), ["cover_letter", "form_answers", "materials", "practice_questions", "summary", "thank_you"]);
});

test("3G.1: the dialog summary is short, counts what was taken out and never names it", () => {
  const summary = aiRequestSummary(REQUEST);
  assert.match(summary.cost, /one request.*Not retried automatically\. Cancel sends nothing\./);
  assert.match(summary.sent, /^Sends: your resume text/);
  assert.match(summary.privacy, /2 skills you left out and 1 evidence item you marked Ignore/);
  assert.match(summary.privacy, /not told what was taken out/);
  assert.equal(aiRequestSummary(null), null);
});

test("3G.1: every AI writing feature uses the one preview-driven dialog", () => {
  const uses = {
    "components/preparation/CoverLetterSection.jsx": "COVER_LETTER",
    "components/applications/ApplicationDetailsDrawer.jsx": "MATERIALS",
    "components/preparation/AnswersSection.jsx": "FORM_ANSWERS",
    "components/interviewPrep/QuestionsSection.jsx": "PRACTICE_QUESTIONS",
    "components/interviewPrep/NotesSection.jsx": "THANK_YOU",
    "components/profile/SummarySection.jsx": "SUMMARY",
  };
  for (const [file, feature] of Object.entries(uses)) {
    const source = read(`./${file}`);
    assert.match(source, /<AiConfirmDialog/, file);
    assert.match(source, new RegExp(`feature: AI_FEATURES\\.${feature}`), file);
    assert.match(source, /async \(consent\) =>/, `${file}: the confirm handler receives the dialog's key`);
  }
  // Every paid call in the app carries the key (insights carry their own, Phase 3G).
  const PAID = /(generate-materials|form-assistance|generate-cover-letter|interview-questions\/generate|thank-you\/generate)/;
  for (const file of sourceFiles(here("."))) {
    for (const line of readFileSync(file, "utf8").split("\n")) {
      if (/api(Request)?\(/.test(line) && PAID.test(line)) assert.match(line, /withConsent\(/, `${file}: ${line.trim()}`);
    }
  }
  assert.match(read("./components/profile/SummarySection.jsx"), /text: original \|\| null, consent \}/);
});

test("3G.1: the dialog waits for the preview, then shows short lines and the full lists behind Details", async () => {
  const Dialog = await compileComponent(here("components/interviewPrep/AiConfirmDialog.jsx"));
  const props = { open: true, title: "Generate a cover letter draft?", purpose: "Writes a first draft.", preview: { feature: "cover_letter", application_id: 1 }, confirmLabel: "Generate draft", busy: false, error: "", onConfirm: noop, onCancel: noop };
  const waiting = renderToHtml(Dialog, props);
  assert.match(waiting, /Checking what would be sent\.\.\./);
  assert.match(waiting, /disabled=""/);
  const ready = renderToHtml(Dialog, { ...props, errorRequest: REQUEST });
  assert.match(ready, /Generate draft<\/button>/);
  assert.doesNotMatch(ready, /disabled=""/);
  assert.match(ready, /Sends: your resume text and profile facts/);
  assert.match(ready, /Taken out before sending: 2 skills/);
  assert.match(ready, /Saved as a new version/);
  assert.match(ready, /<details class="ai-request-details">/);
  assert.match(ready, /The job posting is sent as it is, so it may still name a skill you left out/);
  const failed = renderToHtml(Dialog, { ...props, error: "This app could not take every skill you left out of matching... so nothing was sent." });
  assert.match(failed, /nothing was sent/);
  assert.match(failed, /disabled=""/, "no preview - nothing can be confirmed");
});

test("3G.1: saved AI content shows when privacy choices changed, and text naming a left-out skill", async () => {
  assert.match(outdatedText(["privacy"]), /the skills you leave out or the evidence you ignore have changed/);
  assert.match(outdatedText(["profile"]), /your profile has changed/);
  assert.match(outdatedText(["profile", "job", "privacy"]), /your profile, this job's details and the skills you leave out/);
  assert.equal(outdatedText(["unknown"]), "");
  assert.match(leftOutSkillsText(["Flask"]), /^This text names Flask - a skill you have since left out of matching\. Review or remove it/);
  assert.match(leftOutSkillsText(["Flask", "Terraform"]), /names Flask and Terraform - skills/);
  assert.equal(leftOutSkillsText([]), "");
  const Card = await compileComponent(here("components/interviewPrep/QuestionCard.jsx"));
  const question = { id: 1, category: "technical", question: "How did you structure your Flask routes?", source: "ai", hint: "", ai_suggestion: "Blueprints.", ai_warnings: [], answer: "", star: {}, practiced: false, revision: 1, mentions_left_out_skills: ["Flask"] };
  const html = renderToHtml(Card, { question, draft: null, onDraft: noop, expanded: true, onToggle: noop, editable: true, onSave: noop, onPracticed: noop, onDelete: noop, busy: false });
  assert.match(html, /This text names Flask - a skill you have since left out of matching/);
  for (const file of ["components/preparation/CoverLetterSection.jsx", "components/preparation/DocumentsSection.jsx"]) {
    // Phase 3G.2 (changed assertion): one combined warning instead of the two separate ones.
    assert.match(read(`./${file}`), /materialWarningText\([a-z?.]+current\?\.outdated_reasons, [a-z?.]+current\?\.mentions_left_out_skills\)/, file);
  }
});

test("3G.1: the scope is stated where the choices are made and on Privacy & Data Use", () => {
  assert.ok(PRIVACY_FACTS.sent.some((line) => /taken out first - for every AI action, not only matching/.test(line)));
  assert.ok(PRIVACY_FACTS.sent.some((line) => /A job posting is sent as written/.test(line)));
  assert.ok(!PRIVACY_FACTS.aiActions.some((line) => /AI job analysis/.test(line)), "the retired analysis is not listed");
  const evidence = read("./components/profile/EvidenceSection.jsx");
  assert.match(evidence, /The same\s+choices apply to every AI feature/);
  assert.match(evidence, /and\s+every AI feature, use this evidence without the items you ignored/);
  assert.match(evidence, /also taken out of everything sent to the AI/);
});

test("3G.1: years met only with related work or unclear roles show 'Experience needs confirmation'", async () => {
  const { experienceDurations, checkRows, EXPERIENCE_CONFIRM_TEXT } = await import("./localMatch.js");
  assert.equal(EXPERIENCE_CONFIRM_TEXT, "Experience needs confirmation");
  assert.deepEqual(experienceDurations({ verified_months: 14, transferable_months: 62, unclear_area_months: 0, unclear_records: 1 }), [
    "Verified in this kind of work: 1 year 2 months",
    "Related work (the employer decides if it counts): 5 years 2 months",
    "1 role has unclear dates",
  ]);
  assert.deepEqual(experienceDurations(null), []);
  const rows = checkRows({ experience: { status: "transferable", text: "The posting asks for 3+ years.", needs_confirmation: true, durations: { verified_months: 0, transferable_months: 40 } } });
  assert.equal(rows[0].needsConfirmation, true);
  assert.match(rows[0].durations[0], /^Related work/);
  const source = read("./components/discover/JobListItem.jsx");
  assert.match(source, /match\?\.experienceNeedsConfirmation && !filtered && !match\.excluded/);
  assert.match(read("./components/discover/LocalMatch.jsx"), /row\.needsConfirmation/);
});

test("3G.1: insights in priority order - required to review first, preferred later as optional, projects to discuss apart", async () => {
  const { insightSections } = await import("./careerInsights.js");
  const content = {
    sections: {
      role_overview: { text: "Builds tools.", posting_facts: "" },
      fit: [{ advice: "Explain Course Planner.", evidence: ["Python or Java: met through Python - Course Planner"], requirement_classes: ["required"], fact_types: ["project"] }],
      requirements_to_review: [
        { advice: "AWS is optional.", requirements: ["AWS"], requirement_classes: ["preferred"], fact_types: [] },
        { advice: "Docker is required.", requirements: ["Docker"], requirement_classes: ["required"], fact_types: [] },
      ],
      interview_topics: [
        { advice: "Walk through Course Planner.", requirement_classes: [], fact_types: ["project"] },
        { advice: "Review REST basics.", requirement_classes: [], fact_types: [] },
      ],
      next_steps: [{ advice: "Build a small Docker image.", requirement_classes: [], fact_types: [] }],
    },
  };
  const keys = insightSections(content).map((section) => section.key);
  assert.deepEqual(keys, ["role_overview", "required_to_review", "fit", "projects_to_discuss", "preferred_to_review", "interview_topics", "next_steps"]);
  const sections = Object.fromEntries(insightSections(content).map((section) => [section.key, section]));
  assert.equal(sections.required_to_review.items[0].advice, "Docker is required.");
  assert.equal(sections.preferred_to_review.title, "Preferred qualifications (optional)");
  // Saved before Phase 3G.1 (no classes): every review item counts as required, topics stay together.
  const old = insightSections({ sections: { requirements_to_review: [{ advice: "AWS." }], interview_topics: [{ advice: "A." }] } });
  assert.deepEqual(old.map((section) => section.key), ["required_to_review", "interview_topics"]);
  // Phase 3G.2 (changed assertion): the kind is worked out per item in careerInsights.js.
  assert.match(read("./careerInsights.js"), /AI suggestion · learning opportunity/);
  assert.match(read("./components/discover/CareerInsights.jsx"), /item\.kind\.text/);
});

test("3G.1: preference notes are shorter (about 30% fewer characters) and keep what each choice does", async () => {
  const { PREFERENCE_USE, preferenceUse } = await import("./profileWorkspace.js");
  const total = Object.values(PREFERENCE_USE).reduce((sum, use) => sum + use.text.length, 0);
  assert.ok(total < 1400, `preference notes are ${total} characters (were 1887 in Phase 3G)`);
  for (const key of ["work_arrangements", "preferred_locations", "employment_types"]) {
    assert.match(preferenceUse(key, { [key]: "only" }).text, /never deleted/);
    assert.match(preferenceUse(key, {}).text, /still shown/);
  }
});

test("3G.1 mobile: short page title on narrow phones, the count once, the date without the age, named sticky actions", async () => {
  const { shortPageTitle, pageTitle } = await import("./components/layout/navigation.js");
  assert.equal(shortPageTitle(pageTitle("discover")), "Discover");
  assert.equal(shortPageTitle(pageTitle("interviews")), "Interviews");
  const { sameCount } = await import("./localMatch.js");
  assert.equal(sameCount("2 of 3 required qualifications are matched: Python", "2 of 3 required qualifications matched"), true);
  assert.equal(sameCount("Docker has no evidence", "2 of 3 required qualifications matched"), false);
  const panel = read("./components/discover/JobDetailsPanel.jsx");
  assert.match(panel, /!summaryLines\.some\(\(line\) => sameCount\(line, match\.coverageText\)\)/);
  assert.match(panel, /age && !phone \?/);
  assert.match(panel, /className="jd-sticky-actions" role="region" aria-label="Job actions"/);
  const css = read("./styles/layout.css");
  assert.match(css, /@media \(max-width: 430px\) \{\s*\.topbar-title-full \{\s*display: none;/);
});

test("3G.1 material states: temporary, saved, outdated and affected by privacy are named apart", async () => {
  const { materialStates } = await import("./materials.js");
  const keys = (options) => materialStates(options).map((state) => state.key);
  assert.deepEqual(keys({ saved: false }), ["temporary"]);
  assert.deepEqual(keys({ saved: true, version: 3 }), ["saved"]);
  assert.equal(materialStates({ saved: true, version: 3 })[0].text, "Saved · version 3");
  assert.deepEqual(keys({ saved: true, dirty: true }), ["temporary", "saved"]);
  assert.deepEqual(keys({ saved: true, outdatedReasons: ["job"] }), ["saved", "outdated"]);
  // A privacy change alone is "affected by privacy changes", not "outdated".
  assert.deepEqual(keys({ saved: true, outdatedReasons: ["privacy"] }), ["saved", "privacy"]);
  assert.deepEqual(keys({ saved: true, leftOutSkills: ["Terraform"] }), ["saved", "privacy"]);
  assert.deepEqual(keys({ saved: true, outdatedReasons: ["unknown_reason"] }), ["saved"]);
  for (const file of ["./components/preparation/CoverLetterSection.jsx", "./components/preparation/DocumentsSection.jsx"]) {
    assert.match(read(file), /<MaterialStates/);
  }
});

test("3G.2: an answer cut off at the output limit is explained, not shown as a generic failure", async () => {
  const { INSIGHT_ERRORS, insightErrorText } = await import("./careerInsights.js");
  assert.match(INSIGHT_ERRORS.ai_output_limit, /output limit .* not retried\. The provider may still count it/);
  assert.match(insightErrorText({ code: "ai_output_limit", message: "server text" }), /output limit/);
  assert.match(INSIGHT_ERRORS.ai_response_incomplete, /before it was complete/);
});
