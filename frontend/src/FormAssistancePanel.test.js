// Renders the real FormAssistancePanel component (compiled with
// Rolldown, which Vite already ships) and checks what the user sees.
// Also checks the source for the "no AI call unless clicked" rule.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { rolldown } from "rolldown";

import {
  applyAiAnswers,
  clearDraftState,
  createPanelState,
  editField,
  saveDraftState,
} from "./formAssistance.js";

const require = createRequire(import.meta.url);
const here = (path) => fileURLToPath(new URL(path, import.meta.url));

const EXTERNALS = {
  react: pathToFileURL(require.resolve("react")).href,
  "react/jsx-runtime": pathToFileURL(require.resolve("react/jsx-runtime")).href,
  "../api": pathToFileURL(here("./api.js")).href,
  // The same module instance as this test's import, so the shared
  // in-memory store is the same one the component reads.
  "../formAssistance": new URL("./formAssistance.js", import.meta.url).href,
};

async function compileComponent() {
  const bundle = await rolldown({
    input: here("./components/FormAssistancePanel.jsx"),
    external: (id) => id in EXTERNALS,
    transform: { jsx: { runtime: "automatic" } },
    logLevel: "silent",
  });
  const { output } = await bundle.generate({ format: "esm" });
  let code = output[0].code;
  for (const [specifier, url] of Object.entries(EXTERNALS)) {
    code = code.replaceAll(`from "${specifier}"`, `from "${url}"`);
  }
  assert.doesNotMatch(code, /from "(?!file:)/); // every import rewritten
  const file = join(mkdtempSync(join(tmpdir(), "fa-panel-")), "panel.mjs");
  writeFileSync(file, code);
  return (await import(pathToFileURL(file).href)).default;
}

const { createElement } = await import(EXTERNALS.react);
const { renderToStaticMarkup } = require("react-dom/server");
const Panel = await compileComponent();

const SAVED_JOB = { id: 501, title: "Backend Intern", company: "Example Tech", status: "Saved" };
const PREPARING_JOB = { ...SAVED_JOB, id: 502, status: "Preparing" };

function render(application, api) {
  const calls = [];
  const recordingApi =
    api ||
    (async (path, options) => {
      calls.push({ path, options });
      return null;
    });
  const html = renderToStaticMarkup(
    createElement(Panel, { application, onClose() {}, onMarkPreparing() {}, api: recordingApi }),
  );
  return { html, calls };
}

const count = (html, text) => html.split(text).length - 1;

test("opening the panel renders all three sections without calling anything", () => {
  const { html, calls } = render(SAVED_JOB);

  assert.deepEqual(calls, []); // rendering alone never calls the backend
  for (const heading of ["A. Personal Information", "B. AI-Assisted Answers", "C. Your Answers Required"]) {
    assert.ok(html.includes(heading), heading);
  }
  assert.ok(html.includes("Nothing is submitted from here."));
  assert.ok(html.includes("Generate AI Drafts"));
  assert.ok(html.includes("Only runs when you click."));
  assert.ok(html.includes("No drafts yet."));
  assert.ok(html.includes("Loading your profile..."));
});

test("there is no submit, apply or agree control in the panel", () => {
  const { html } = render(SAVED_JOB);

  assert.doesNotMatch(html, /type="submit"|<form/i);
  assert.doesNotMatch(html, />[^<]*(Submit|Mark as Applied|I agree|Accept)[^<]*</);
  assert.doesNotMatch(html, /type="checkbox"/);
});

test("sensitive questions are empty and marked as needing the user", () => {
  const { html } = render(SAVED_JOB);

  assert.equal(count(html, "Your input required"), 7); // 6 fields + legend
  assert.ok(html.includes("never sent to"));
  assert.ok(html.includes("Legal attestations (your notes)"));
  assert.ok(html.includes("not an answer or agreement"));
});

test("Set status to Preparing is offered only for Saved jobs", () => {
  assert.ok(render(SAVED_JOB).html.includes("Set status to Preparing"));
  assert.ok(!render(PREPARING_JOB).html.includes("Set status to Preparing"));
});

test("drafts, warnings, character counts and copy buttons are shown", () => {
  let state = applyAiAnswers(createPanelState({ name: "Jane Doe" }), {
    why_this_role: "Because of visa sponsorship.",
    short_professional_summary: "CS student.",
    skills_to_highlight: ["Python", "SQL"],
    review_warnings: [
      {
        field: "why_this_role",
        topic: "visa sponsorship",
        message: "This draft mentions visa sponsorship. Check it and answer that topic yourself.",
      },
    ],
  });
  state = editField(state, "drafts", "short_professional_summary", "My own summary.");
  saveDraftState(SAVED_JOB.id, state);

  try {
    const { html } = render(SAVED_JOB);

    assert.ok(html.includes('role="alert"'));
    assert.ok(html.includes("Check these drafts - they mention a sensitive topic"));
    assert.ok(html.includes("<em>Why do you want this position?:</em>"));
    assert.ok(html.includes("AI draft - check warning"));
    assert.ok(html.includes("Edited by you"));
    assert.ok(html.includes("Undo edits"));
    assert.ok(html.includes("Regenerate AI Drafts"));
    assert.ok(html.includes("28 characters")); // "Because of visa sponsorship."
    assert.ok(html.includes("15 characters")); // "My own summary."
    assert.ok(html.includes("10 characters · one item per line")); // "Python\nSQL"
    assert.ok(html.includes("Python\nSQL"));
    // 8 personal (incl. location) + 8 drafts + 5 sensitive (attestation notes: no copy)
    assert.equal(count(html, ">Copy</button>"), 21);
    assert.ok(html.includes('value="Jane Doe"'));
  } finally {
    clearDraftState(SAVED_JOB.id);
  }
});

test("each panel shows only its own application's work", () => {
  saveDraftState(SAVED_JOB.id, applyAiAnswers(createPanelState(null), { why_this_role: "Only for 501" }));

  try {
    assert.ok(render(SAVED_JOB).html.includes("Only for 501"));
    assert.ok(!render(PREPARING_JOB).html.includes("Only for 501"));
  } finally {
    clearDraftState(SAVED_JOB.id);
  }
});

// ---------------------------------------------------------
// Source checks: when the AI may be called
// ---------------------------------------------------------

const panelSource = readFileSync(here("./components/FormAssistancePanel.jsx"), "utf8");
const pageSource = readFileSync(here("./pages/ApplicationsPage.jsx"), "utf8");
// Prepare Application lives in the details drawer since Phase 2C.
const drawerSource = readFileSync(here("./components/applications/ApplicationDetailsDrawer.jsx"), "utf8");
const hookSource = readFileSync(here("./useApplications.js"), "utf8");

test("the AI request happens only in the click handler", () => {
  assert.equal(count(panelSource, "requestAiDrafts("), 1);
  const handler = panelSource.slice(
    panelSource.indexOf("const handleGenerate"),
    panelSource.indexOf("const handleClearAll"),
  );
  assert.ok(handler.includes("requestAiDrafts(api, applicationId)"));
  assert.ok(panelSource.includes("onClick={handleGenerate}"));
  assert.ok(!panelSource.includes("/form-assistance")); // no direct calls
  assert.ok(!pageSource.includes("/form-assistance"));
  assert.ok(!drawerSource.includes("/form-assistance"));
  assert.ok(!hookSource.includes("/form-assistance"));
});

test("effects only load the profile and keep work", () => {
  const effects = panelSource.split("useEffect(").slice(1);
  for (const effect of effects) {
    assert.ok(!effect.slice(0, effect.indexOf("}, [")).includes("requestAiDrafts"));
    assert.ok(!effect.slice(0, effect.indexOf("}, [")).includes("handleGenerate"));
  }
});

test("opening the panel does not change the application", () => {
  const start = drawerSource.indexOf("const togglePreparePanel");
  const toggle = drawerSource.slice(start, drawerSource.indexOf("\n  };", start));
  assert.ok(start > 0);
  assert.ok(toggle.includes("setOpenPanelId"));
  assert.doesNotMatch(toggle, /apiRequest|fetch|await|status|onRequest|onMark/);
  // The Prepare button does nothing but toggle the panel.
  assert.ok(drawerSource.includes("onClick={() => togglePreparePanel(application.id)}"));
  assert.equal(count(drawerSource, "togglePreparePanel("), 1);
  // The panel (and its section) is offered only to Saved/Preparing jobs.
  assert.ok(drawerSource.includes("const notApplied = canMarkAsApplied(application);"));
  assert.ok(drawerSource.includes("{openPanelId === application.id && notApplied && ("));
  assert.ok(drawerSource.includes('{notApplied && (\n            <div data-section="preparation">'));
  // The page never renders the panel itself.
  assert.ok(!pageSource.includes("FormAssistancePanel"));
});

test("a malformed reply is checked before the state update", () => {
  const handler = panelSource.slice(
    panelSource.indexOf("const handleGenerate"),
    panelSource.indexOf("const handleClearAll"),
  );
  const check = handler.indexOf("if (!isReadableAnswers(answers))");
  const update = handler.indexOf("setState((current) => applyAiAnswers");
  assert.ok(check > 0 && update > check);
});

test("drafts finished after the panel closed are kept", () => {
  const handler = panelSource.slice(
    panelSource.indexOf("const handleGenerate"),
    panelSource.indexOf("const handleClearAll"),
  );
  assert.ok(handler.includes("saveDraftState(applicationId, applyAiAnswers(saved, answers))"));
});

test("draft boxes are read-only while drafts are generating", () => {
  assert.ok(panelSource.includes("readOnly={generating}"));
});
