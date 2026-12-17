# Phase 2 release notes

Phase 2 replaced the first React screens with a designed, responsive
frontend and added the storage behind it. It ran from 2026-12-15 to
2026-12-16 on the local branch `phase2-ui-redesign` (based on
`safety-fixes`), in seven steps, 2A to 2G. Phase 2 has not been merged
or pushed.

## What changed

**2A: design system, navigation and Dashboard.** Shared tokens
(colour, type, spacing, radius), components (buttons, badges, dialogs,
drawers, empty states), a sidebar on desktop and a bottom bar on phones,
and a new Dashboard.

**2B: Discover.** A list-and-details layout with filters, the AI job
analysis shown with its reasoning, and a phone layout. Vite was updated
to 8.4.4 after `npm audit`.

**2C: Applications.** A tracker with table, list and Kanban board
views, a details drawer, and search, filters and sort.

**2D: application preparation.** A workspace per application:
checklist, cover letter editor with versions, AI answer suggestions,
private questions that are never stored, documents, a final review, and
Word or print-to-PDF export. Materials are saved in new tables.

**2E: Interviews.** A calendar and list of interview rounds, scheduling
and rescheduling with history, and an interview preparation workspace
(questions, practice mode, company research prompts, notes). Past
interviews are never marked completed automatically.

**2F: Profile and resume.** A structured profile in sections, a
completeness score out of 11, resume upload with a side-by-side review before
anything is applied, a version check so two tabs cannot overwrite each
other, and a Privacy section that states what is stored, kept in the
browser and sent to the AI.

**2G: polish, correctness and cleanup.**
- Completeness is computed by the backend, so Profile and Dashboard
  agree (an empty profile shows 0 of 11).
- An AI claim guard removes whole sentences that the profile does not
  support. Placeholders such as `[course name]` block "reviewed" and
  make exports ask first.
- Resume import finds exact and possible duplicates.
- One shared notice for edit conflicts. Unsaved import choices,
  practice answers and interview notes ask before they are discarded.
- Practice counts are the same on every page.
- Phone layouts are tighter. Touch targets are at least 24px. Colour
  tokens meet WCAG AA contrast.
- Dead code was removed: Phase 1 components and 236 unused CSS rules.
  The old interview-prep endpoint is marked deprecated.
- Docs: `docs/` (setup, testing, migrations, privacy, preferences).

## Numbers at the end of Phase 2

- Tests: backend 866 passed with no warnings; frontend 390 passed; lint
  has no warnings (Phase 2G.1).
- Build: main JS 476.7 kB (140.0 kB gzip). CSS 167.5 kB, down from
  180.6 kB at the start of 2G. Pages and charts load lazily.
- 400 applications with 160 interviews (production build, desktop
  Chrome): Applications opens in about 10 ms, search takes about 30 ms,
  and Interviews opens in about 360 ms the first time.

## Known limitations

1. Four job preferences are saved but not used yet: experience level,
   preferred technologies, excluded keywords and career areas (see
   [PREFERENCES.md](PREFERENCES.md)).
2. Only PDF resumes. Scanned PDFs without a text layer give no text.
   The original file is not kept, by design.
3. Imported records arrive as text lines. Dates, school or employer are
   not split into fields.
4. The version check covers the whole profile, so an edit in another tab
   to any section asks you to review before saving.
5. Reminders use the application's current interview date. There are
   no per-round reminder settings, no calendar export (.ics) and no
   calendar sync.
6. Company research gives prompts only; nothing is looked up online.
7. The backend keeps no status history. Drag and drop on the board
   needs a mouse; on phones, use "Move to".
8. AI answer suggestions for an application regenerate all eight
   together. Saved answers are never overwritten.
9. PDF export uses the browser's print dialog.
10. Private answers and unsaved notes are lost on reload, by design (the
    app asks first).
11. The first visit to Interviews takes about 0.3 s more than other
    pages: the request starts when the lazily loaded page is shown.
12. No user accounts. It is a single-user local app.
13. Tested with automated audits, keyboard checks and phone-size
    emulation in Chrome. Not tested on real phones or tablets, with
    screen readers, or in Safari or Firefox.
14. Resume uploads decided before Phase 2F still hold their extracted
    text in the local database until you remove your resume (start-up
    never rewrites stored data). Newer decided uploads keep only the
    file name, size, date and decision.

## Recommendations for Phase 3

In rough order of value:

1. **Review and merge.** Look at the Phase 2G screenshots, then merge
   `phase2-ui-redesign` into `main` when you are happy with it.
2. **Decide on the history email and how to publish.** An earlier
   commit on `main` (already on GitHub) has a personal email address in
   two backend files. It is gone from the current code. Removing it from
   history means rewriting history and force-pushing, so that is your
   decision. The unpublished commits carry a university address; see
   [PUBLISHING.md](PUBLISHING.md) for a plan that publishes without it
   and without a force push.
3. **Use the saved preferences.** Use the four reserved preferences in
   Discover filtering and ranking, or remove them from the form.
4. **Per-round reminders and .ics export**, keeping the rule that
   nothing is sent without the user's consent.
5. **Test on real devices and with a screen reader** (VoiceOver on
   iPhone and Mac, TalkBack on Android). Check in Safari and Firefox.
6. ~~Move start-up to FastAPI's lifespan handler~~ (done in Phase 2G.1;
   no deprecation warnings left).
7. **Status history** for applications (when each status changed).
8. **Retire `POST /applications/{id}/interview-prep`** once nothing
   uses it. It is deprecated now.
9. **Start loading Interviews data with the page** (or prefetch it)
   to remove the first-visit delay.
10. **Consider CI** (GitHub Actions) for the two test suites and lint,
    with no secrets and no network.
