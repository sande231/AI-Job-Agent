import assert from "node:assert/strict";
import test from "node:test";

import { CONTACT_FIELDS, keptFieldsMessage, safeLink } from "./profile.js";

test("all five contact fields are shown", () => {
  assert.deepEqual(
    CONTACT_FIELDS.map((field) => field.key),
    ["email", "phone", "linkedin_url", "github_url", "portfolio_url"],
  );
});

test("safeLink accepts http and https links", () => {
  assert.equal(safeLink("https://github.com/janedoe"), "https://github.com/janedoe");
  assert.equal(safeLink("http://janedoe.dev"), "http://janedoe.dev/");
});

test("safeLink refuses scripts, emails and plain text", () => {
  assert.equal(safeLink("javascript:alert(1)"), null);
  assert.equal(safeLink("data:text/html,hi"), null);
  assert.equal(safeLink("mailto:jane@example.org"), null);
  assert.equal(safeLink("janedoe.dev"), null);
  assert.equal(safeLink(null), null);
  assert.equal(safeLink(undefined), null);
});

test("keptFieldsMessage is empty when nothing was kept", () => {
  assert.equal(keptFieldsMessage([]), "");
  assert.equal(keptFieldsMessage(undefined), "");
});

test("keptFieldsMessage names the kept fields in plain words", () => {
  assert.equal(
    keptFieldsMessage(["phone", "github_url"]),
    "Your new resume did not include: phone, GitHub. " +
      "Your previously saved values were kept.",
  );
});
