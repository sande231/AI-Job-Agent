# Commit map: original and sanitized branch

On 2026-12-19 the 212 commits of `phase2-ui-redesign` that were not yet on
GitHub were rewritten once, with the project owner's authorization. The
only change was the author and committer email, which became the GitHub
noreply address. File contents, trees, messages, names, timestamps and
order are unchanged; this was checked for every commit, and again for
this table (same tree, same message, same dates for each pair).

- `phase2-ui-redesign-sanitized` (local), pushed as
  `origin/phase2-ui-redesign`, ends at `e961229`. All later work is
  committed on it.
- `phase2-ui-redesign` (local only, ends at `3737077`) is the original.
  It is kept for reference and **must never be pushed**.

Documents written before 2026-12-19 cite commits by their original
hashes (left column). The same commit on the sanitized branch is in the
right column.

| Original | Sanitized | Subject |
|---|---|---|
| `46de669` | `2505bac` | Add email scheduler on/off switch and move notification address to .en... |
| `84cc2ab` | `4e0d027` | Enforce USER INPUT REQUIRED for sensitive form-assistance fields |
| `c8f6392` | `c6bfdf8` | Return real HTTP status codes with a standard error format |
| `5493829` | `c459835` | Keep the complete candidate profile across restarts and re-uploads |
| `2d3ac56` | `2c26284` | Save the complete AI job analysis and keep it available |
| `3e1faae` | `cb761e6` | Separate saving a job from applying, with a full status lifecycle |
| `2a8b611` | `be15f4d` | Add the Prepare Application (form assistance) panel to Applications |
| `9981ed9` | `a0919ad` | Fix unreadable fields in dark mode and mobile overflow (browser check) |
| `16c8611` | `297f2d9` | Make the candidate profile editable and protect edits on re-upload |
| `3fe40ba` | `cf2ea1b` | Use the edited profile in AI features, discovery and form assistance |
| `376fbdd` | `84b4a9c` | Guard the real database from automated tests |
| `ff26464` | `73a88ea` | Allow form assistance only for Saved / Preparing applications |
| `810d8c3` | `d94915c` | Stop two tabs from silently overwriting profile edits |
| `60475ec` | `cc7dbff` | Use all job preferences in live discovery, with honest fit labels |
| `bb994cb` | `62f7f60` | Tidy .gitignore and remove a duplicated database helper |
| `be652aa` | `2809cee` | Raise contrast of pale helper text to meet WCAG AA |
| `2a15c7a` | `24545bd` | Small Phase 1 fixes: live connection status, mobile layout, dates |
| `164a787` | `30eb8ba` | Update handoff: Phase 1 complete, results, test rules and review findi... |
| `9b101cd` | `b95438a` | Phase 2A: design system and reusable UI components |
| `fbe7815` | `6ac8248` | Phase 2A: navigation and responsive app layout |
| `19316f4` | `073f692` | Phase 2A: dashboard redesign |
| `995824c` | `37ed359` | Update vite to 8.4.4 and source-map-js to 1.3.0 (npm audit) |
| `6a8d5aa` | `6aaa9a3` | Phase 2B: discovery layout, toolbar and filters |
| `b9c0a49` | `736f4d0` | Phase 2B: job details panel and AI analysis |
| `3b02ee3` | `3760436` | Phase 2B: mobile verification, regression tests and handoff |
| `2887410` | `94c7101` | Phase 2B follow-ups: search, run banners, selection and phone sections |
| `f729a99` | `22d4bf3` | Phase 2C: application tracker logic |
| `22a7aa8` | `fc3fbbd` | Phase 2C: applications workspace, table, list and details drawer |
| `5584466` | `60273ef` | Phase 2C: Kanban board with safe drag and drop |
| `356f20b` | `d7d7968` | Phase 2C: Dashboard opens filtered application views |
| `e4898be` | `0194e72` | Phase 2C: phone overflow and contrast fixes, handoff notes |
| `c79ac19` | `2dc0c3d` | Phase 2D.0: Phase 2C polish |
| `8685227` | `6b944fb` | Phase 2D.1: Application preparation workspace |
| `e3963d0` | `95bee5f` | Phase 2D.2: Persistent application materials and readiness checklist |
| `19481a0` | `c3473ea` | Phase 2D.3: Cover letter editor |
| `c65e513` | `a71a437` | Phase 2D.4: AI answer cards and private questions |
| `3a841e4` | `a63db39` | Phase 2D.5: Document library and final review |
| `ed9dbb2` | `dc39d27` | Phase 2D.6: Cover letter export (Word and PDF) |
| `2a41818` | `37c7b78` | Phase 2D: handoff notes (workspace, saved materials, privacy, exports) |
| `2747a50` | `749a8e3` | Phase 2E.0: Phase 2D polish |
| `e2dbfff` | `dea4f78` | Phase 2E.8: interview rounds, preparation storage and endpoints (backe... |
| `f1fc6d7` | `5aaf03e` | Phase 2E.8: keep both time zones in reschedule history |
| `98616b2` | `3ac26b1` | Phase 2E.1-2E.2: interview logic (dates, time zones, groups, summary, ... |
| `20e719c` | `7e23778` | Phase 2E.1-2E.3: Interviews page redesign |
| `7cdd546` | `08c727c` | Phase 2E.4-2E.7: interview preparation workspace |
| `4220762` | `5d8c98e` | Phase 2E: delete confirmations mention interview records |
| `e038809` | `655ec6a` | Phase 2E.9: readable relative times, AA contrast, all summary counts v... |
| `b4c6970` | `4cb6c92` | Phase 2E.5: reset question filters per section; clearer AI result mess... |
| `78fefb7` | `73b4629` | Phase 2E: handoff notes (Interviews page, preparation workspace, stora... |
| `3f1fcf8` | `c7cd49d` | Phase 2F.0: replace invented personal achievements in AI interview sug... |
| `a31d9a2` | `6f8f924` | Phase 2F.0: questions to ask the interviewer - saved for interview, pr... |
| `920e03e` | `252c9b4` | Phase 2F.0: Phase 2E review fixes (calendar, phone layout, practice mo... |
| `13cf682` | `d999d4e` | Phase 2F: progress log in the handoff (2F.0 done) |
| `331633f` | `4a765c9` | Phase 2F backend: structured profile records, new sections, transparen... |
| `aa46e68` | `75785ee` | Phase 2F backend: catalog categories; decided resume uploads no longer... |
| `5d632ab` | `485e048` | Phase 2F frontend: Profile & Resume workspace (overview, personal info... |
| `fdda676` | `79daabb` | Phase 2F: progress log (2F.1-2F.12 done) |
| `e4a882e` | `63ef36d` | Phase 2F: review and responsive fixes (records offered one by one in i... |
| `624a002` | `7d530f3` | Phase 2F.13: integration tests (outdated flags, preferences never sent... |
| `b1c1af4` | `a6fece5` | Phase 2E fix: interview summary labels wrap inside their pills on phon... |
| `50bdf2b` | `bf0a211` | Phase 2F: load the Profile page on demand (main bundle back under 500 ... |
| `be8806c` | `78514cc` | Phase 2F: handoff - complete (features, database, data-minimization de... |
| `1009053` | `44bd49f` | Phase 2G: progress log (backups done) |
| `39e8f2f` | `89a3931` | Phase 2G.2: empty profile shows 0 of 11 with onboarding actions (Profi... |
| `2081eb0` | `2dfe17d` | Phase 2G.3: AI claim guard removes whole unsupported sentences (result... |
| `3786d3c` | `a0c842b` | Phase 2G.4: resume import marks exact and possible duplicates (records... |
| `ebbe802` | `15e89f7` | Phase 2G: progress log (steps 2-4) |
| `d440a76` | `b7e9282` | Phase 2G.5: one shared conflict notice per profile section (no duplica... |
| `cf7dbd9` | `b0000ab` | Phase 2G.6: one practice-question counter - the Interviews page no lon... |
| `ac5dc77` | `7f67ec5` | Phase 2G.7: mobile polish - interview stats stack number above label (... |
| `33bd903` | `8631637` | Phase 2G.7: phone headers - interview round selector on one row (dupli... |
| `326cee2` | `5d38425` | Phase 2G.8: desktop polish - repeated dark text shades, 11px size and ... |
| `a42e6ee` | `5cbc500` | Phase 2G.9: preference audit (docs/PREFERENCES.md: saved / Discover / ... |
| `3009000` | `9302efe` | Phase 2G: progress log (steps 5-9) |
| `59db90e` | `28a0511` | Phase 2G.10: legacy cleanup - removed the unused FormAssistancePanel (... |
| `f962b07` | `4b11e09` | Phase 2G.10: remove 167 Phase 1 CSS rules whose classes no source file... |
| `1b18ec9` | `2ac3c05` | Phase 2G.10: score badge test checks the Phase 2 MatchScoreRing (fixes... |
| `0c926be` | `48ed147` | Phase 2G: progress log (step 10) |
| `b8100e1` | `98c30cd` | Phase 2G.13: phone touch targets at least 24px tall (card titles, link... |
| `0bbbfe2` | `dea0ca8` | Phase 2G: progress log (steps 11-13) |
| `0494131` | `f1cd752` | Phase 2G.16: test fixtures use reserved example/test email domains |
| `88f46e9` | `6f83102` | Phase 2G.16: docs (setup, testing, migrations, privacy, Phase 2 releas... |
| `b504d3c` | `2433e73` | Phase 2G.7 follow-up: bottom bar labels fit at 320px (tighter letter s... |
| `149e2b0` | `a066c1a` | Phase 2G: progress log (steps 14-16), status complete, final test coun... |
| `9043623` | `ebfa662` | Phase 2G.1: populated upgrade tests from all 8 historical schemas (syn... |
| `e4dd8a6` | `c34bf9a` | Phase 2G.1: AI privacy matrix for every AI feature; sentences about vi... |
| `05a5de4` | `770e228` | Phase 2G.1: privacy matrix tidy-up (drop a canary no request could car... |
| `8e58f5c` | `bd3d5d3` | Phase 2G.1: coverage review - app-wide check that nothing can submit a... |
| `9a8dff2` | `03063b1` | Phase 2G.1: FastAPI lifespan replaces the deprecated on_event hooks (s... |
| `778c1a7` | `bbe8306` | Phase 2G.1: docs - publication plan (docs/PUBLISHING.md), test counts,... |
| `e8fef8d` | `d42648d` | Phase 3A: synthetic matching evaluation dataset (9 candidates, 44 jobs... |
| `5e1211b` | `8d4c8d2` | Phase 3A: evaluation candidates use the stored experience-level codes ... |
| `6c54d35` | `6ab32e4` | Phase 3A: current system audit - matching workflow, actual scoring for... |
| `2e1d5b1` | `91292c4` | Phase 3A: matching baseline - measured results on the synthetic datase... |
| `f2add97` | `171b742` | Phase 3A: implementation plan - evidence-based deterministic matching ... |
| `7d082c3` | `f1d7171` | Phase 3A: handoff status and summary, test counts (875 passed + 8 know... |
| `0fb516d` | `2fdc1c7` | Phase 3B: strict AI analysis validation (NaN/Infinity/out-of-range/wro... |
| `08239df` | `0f75f92` | Phase 3B: evidence checks, injection flags, insufficient postings, one... |
| `2dede1f` | `b2645dd` | Phase 3B: evaluation through the full analysis path (3A replies + 14 i... |
| `54c985f` | `c01142c` | Phase 3B: frontend analysis states - one score policy (70/55: Strong /... |
| `08c4b20` | `17650c4` | Phase 3B: UI fixes found in the screenshots - 'Unverified claims' labe... |
| `fd35e50` | `7f12ffe` | Phase 3B: documentation - PHASE3B_RELIABILITY.md (the 8 fixes with roo... |
| `b8e8ba2` | `871bfb1` | Handoff: pause note - Phase 3B complete and committed, remaining tasks... |
| `67c050c` | `0f4cac6` | Handoff: resumed after the pause - Phase 3B had no unfinished task; fu... |
| `a83db69` | `d0eaef1` | Phase 3C: held-out evaluation data written before any extractor or cat... |
| `fca5192` | `af6f70d` | Phase 3C: skill-name recognition - ML (capitals only), golang, gen AI,... |
| `42c30bb` | `367514d` | Phase 3C: deterministic job requirement extraction (services/job_requi... |
| `4d378d1` | `6ba495a` | Phase 3C: "What the posting asks for" in Job Details (read-only) |
| `e33be7d` | `8337692` | Phase 3C: fixes found in the screenshots |
| `2490710` | `5c74b89` | Phase 3C: documentation |
| `429f38e` | `b1029df` | Phase 3C.1: audit of the Phase 3C specification against the code at 24... |
| `98a7a31` | `0f71496` | Phase 3C.1: hand-labelled evaluation data (dev and frozen held-out) |
| `0bfea21` | `19ff5fd` | Phase 3C.1: evaluator, and the unchanged 3C code measured on the new d... |
| `164efd5` | `793203d` | Phase 3C.1: skill catalog expansion, categories, directional relations... |
| `b97f520` | `acbea95` | Phase 3C.1: posting reader with classes, logic, facts and exact eviden... |
| `3674e99` | `1e8cc56` | Phase 3C.1: first held-out run, recorded as-is (rules 3c1.1 at b97f520... |
| `c6bc58d` | `e753389` | Phase 3C.1: fixes after the first held-out run; posting reader tests |
| `7c5e7f4` | `7c856de` | Phase 3C.1: one credit per skill in the legacy matcher; tie-aware rank... |
| `19fb4c5` | `8d1bcc8` | Phase 3C.1: one capped text for both readers; faster mention lookup; b... |
| `ee2b1ba` | `a678d53` | Phase 3C.1: final evaluation file; recorded runs pinned |
| `193c350` | `708217d` | Phase 3C.1: ruled-out remote is not remote; per-fact rule names; group... |
| `43463ca` | `5f677d1` | Phase 3C.1: show the fuller posting reading in Job Details |
| `2b73924` | `840d89a` | Phase 3C.1: one location evidence entry per fact |
| `96e09f6` | `eba2de6` | Phase 3C.1: details read more plainly after the screenshot review |
| `105070b` | `09d5b5e` | Phase 3C.1: rules version 3c1.2 |
| `1b18d7e` | `8723567` | Phase 3C.1: keep the rules-version note free of test vocabulary |
| `9cdb37c` | `4784827` | Phase 3C.1: docs - results, first vs final held-out run, ranking, perf... |
| `745cf22` | `8cc733f` | Phase 3D: hand-labelled resume dataset (dev and frozen held-out), PDFs |
| `a27a3e6` | `2d12abb` | Phase 3D: resume understanding - sections, records, dates, skill evide... |
| `0855420` | `10c687d` | Phase 3D: candidate evidence view, review choices, structured resume i... |
| `8ef26fe` | `4db750c` | Phase 3D: Resume understanding section in Profile & Resume |
| `10f2d79` | `2e24287` | Phase 3D: fixes found in the browser review |
| `7e29a14` | `3dc8e42` | Phase 3D: offline ranking experiment, benchmark, read-once and log pri... |
| `9ec5f09` | `af94719` | Phase 3D: keep the Resume understanding helpers out of the Profile pag... |
| `1f998f0` | `1d71550` | Phase 3D: accented field names kept (rules 3d.4); tests for the post-r... |
| `4e7bbd0` | `723214f` | Phase 3D: docs - resume understanding, candidate evidence, evaluation |
| `be3fd50` | `ac8fb54` | Phase 3E: synthetic matching dataset and relevance grades, frozen befo... |
| `1fa6151` | `eca1122` | Phase 3E: local matching engine (rules 3e.1), career areas, places, ra... |
| `931f450` | `b5fb5a0` | Phase 3E: first held-out run (rules 3e.1), recorded before any held-ou... |
| `4bd4ee1` | `a56b189` | Phase 3E: local matching in the API; discovery saves jobs without AI |
| `76c914d` | `1e30c85` | Phase 3E: pin the first held-out run and reproduce dev and 3A-set resu... |
| `f0cbc59` | `dacb5ec` | Phase 3E: matching benchmark (44/100/500/1,000 jobs, cold and warm, br... |
| `3d14305` | `7ba774f` | Phase 3E: each evidence item shown once per requirement; frontend fixt... |
| `03f6c17` | `c07f0f3` | Phase 3E: compact match lists the skills a posting names (names only, ... |
| `74139a8` | `a8b2946` | Phase 3E: Discover, Dashboard and Applications show the local match |
| `82b37d5` | `a96ca20` | Phase 3E: excluded-keyword text names where the job is (Other saved), ... |
| `9a90f93` | `0e5002c` | Phase 3E: experience-level helper text says a chosen level also flags ... |
| `ab63890` | `f40fe17` | Phase 3E: skills left out of matching stay reversible after the resume... |
| `5fd2d6f` | `76daaa4` | Phase 3E: comment on excluded keywords matches the app (listed last un... |
| `0f80fc3` | `79feae1` | Phase 3E: docs - matching engine (with the audit), ranking policy, eva... |
| `5d7a3d3` | `203d173` | Phase 3E: on phones a saved AI analysis opens with its 'earlier analys... |
| `313c755` | `ea8c0ff` | Phase 3E: years text says when other work was not counted (found in th... |
| `6dde660` | `3671450` | Phase 3E: docs - final test counts; other-work wording and restoring e... |
| `2ca45f9` | `97c9bf6` | Phase 3F: fresh ranking dataset (15 candidates, 60 jobs) and grades wi... |
| `2733d61` | `2d14555` | Phase 3F: flexible and strict preferences (rules 3f.1, policy flexible... |
| `e4ca69e` | `9a7500e` | Phase 3F: ranking comparison (3E, career-first, career+level, flexible... |
| `96fe9fa` | `bb76c00` | Phase 3F: free local explanation and guidance per job (job-specific su... |
| `f014d36` | `c049095` | Phase 3F: local career trends over chosen saved postings (distinct pos... |
| `f630e6f` | `11da27b` | Phase 3F: optional AI career insights for one job - structured facts w... |
| `bc56597` | `ffbc498` | Phase 3F: 69 mocked AI career-insight answers (46 dev, 23 held-out on ... |
| `193b787` | `31eb93d` | Phase 3F: insight checks measured on mocked answers (dev 46, held-out ... |
| `30ea75b` | `e2abe10` | Phase 3F: insight cases store canary emails and links encoded, so eval... |
| `0b79b6e` | `535d3da` | Phase 3F: populated upgrade tests cover 11 historical schemas (adds th... |
| `a6c772c` | `1c4c5a8` | Phase 3F: job details link to an application saved from the job and ma... |
| `1ca5d52` | `20ba9e7` | Phase 3F UI: two dimensions (skills and experience, preferences) with ... |
| `8f1dbec` | `86b1aec` | Phase 3F: benchmark of local explanation and guidance, trends, job det... |
| `8707c5c` | `2288f8c` | Phase 3F UI fixes from the browser screenshots: the Applications drawe... |
| `81acc76` | `6f85798` | Phase 3F docs: AI insights, privacy and cost, evaluation (ranking A-D5... |
| `09275f3` | `a591520` | Phase 3F (Decision 3): POST /ai-match, the old one-step AI match with ... |
| `c572683` | `1f51360` | Phase 3F docs: audit of the AI paths before 3F (shared pieces reused, ... |
| `670a99e` | `9e9001c` | Phase 3G: freeze a fresh ranking set (12 candidates x 46 jobs, split b... |
| `02ea4e8` | `c8eb864` | Phase 3G: claim-probe runner and its first run with the unchanged 3F c... |
| `7edf80f` | `945541b` | Phase 3G: no unintended AI spending - every AI feature uses one client... |
| `d4b44ec` | `b02d60b` | Phase 3G: one reading of a posting's requirements everywhere - cards n... |
| `7c8469e` | `050a9d8` | Phase 3G: freeze 36 fresh claim-probe wordings (24 unsupported, 12 val... |
| `9a6f557` | `725e115` | Phase 3G: insight claims checked against the words of each sentence (r... |
| `0b5338e` | `5d49c74` | Phase 3G: transferable experience for career changers (matching rules ... |
| `9e18c60` | `a052033` | Phase 3G: ranking decision on development data before the held-out run... |
| `93d24ae` | `dd81365` | Phase 3G: the one held-out ranking run (GC08-GC12), after the recorded... |
| `bd2ac4d` | `2161aaa` | Phase 3G: timing at 100 and 1,000 synthetic jobs, cold and warm (same ... |
| `08194ff` | `f9fa338` | Phase 3G: transferable-experience wording names the role ("Your Market... |
| `14df70e` | `54513ce` | Phase 3G: keep the Phase 3G dev comparison made with matching rules 3f... |
| `248a5f9` | `c869891` | Phase 3G: docs - reliability (spending inventory, confirmation and com... |
| `f0e8a98` | `87bb65f` | Phase 3G.1: freeze a fresh evaluation set (30 synthetic candidates x 1... |
| `96b6216` | `2341f3d` | Phase 3G.1: comparison script for the Phase 3G and 3G.1 engines (D4, t... |
| `143be34` | `e6df5db` | Phase 3G.1: freeze 48 new claim-probe wordings and 3 whole answers (pr... |
| `1a0ae1c` | `fb32641` | Phase 3G.1: first run of the new claim probes with the unchanged Phase... |
| `7014831` | `d5aebd0` | Phase 3G.1: one privacy preparation for every AI feature, confirmation... |
| `371a62e` | `bba4b7a` | Phase 3G.1: privacy matrix for every AI feature on the wire, saved AI ... |
| `a7f80ac` | `6e0b21d` | Phase 3G.1: matching rules 3g.2 - nontechnical skills without ordinary... |
| `29a8b7f` | `94f80b2` | Phase 3G.1: "Experience needs confirmation" on job rows and in job det... |
| `1a51b72` | `1b0c047` | Phase 3G.1: decision on development data recorded before the held-out ... |
| `422acaa` | `8a16685` | Phase 3G.1: first held-out run (HC19-HC30, recorded once, never rewrit... |
| `49b5381` | `a2898e4` | Phase 3G.1: AI career insight checks 3g.2 and priority order - no hiri... |
| `f042293` | `53b59aa` | Phase 3G.1: /match-job's successor link points to POST /discovered-job... |
| `b0c9d96` | `254e1e9` | Phase 3G.1: trends skills as one compact table (postings, outright or ... |
| `27d2edb` | `94fa37b` | Phase 3G.1: test that each trends skill row says what the profile show... |
| `79542d1` | `4e1330a` | Phase 3G.1: mobile - short page title on narrow phones (no more "Disco... |
| `383df05` | `8fe284c` | Phase 3G.1: performance at 100/500/1,000/5,000 jobs - posting cache 2,... |
| `7bcf047` | `253f50e` | Phase 3G.1: job row metadata (place, arrangement, type, age) wraps to ... |
| `330448c` | `3e22c2f` | Phase 3G.1: text-style buttons (Edit, Show details, Expand all evidenc... |
| `ac80863` | `3c1ea57` | Phase 3G.1: a skill left out of matching keeps its name at the start o... |
| `5a221f6` | `e50bdc0` | Phase 3G.1: coursework alone never credits CompTIA A+, CompTIA Securit... |
| `9f892b9` | `85827cd` | Phase 3G.1: text-style buttons also at least 24 px wide ('Edit' measur... |
| `d7905e5` | `b296872` | Phase 3G.1 docs: evaluation (frozen data, 17 dev attempts, decision, t... |
| `3554aa1` | `1e9a0f0` | Phase 3G.2: fresh regression set frozen before any matching change - 1... |
| `0023a23` | `eeaba5f` | Phase 3G.2: server-side output-token limit for every AI feature - max_... |
| `071adba` | `f450ed6` | Phase 3G.2: matching corrections (rules 3g.3) and the screenshot fixes... |
| `bdca215` | `71c3178` | Phase 3G.2 evaluation: decision on dev RC01-RC10 (all 8 checks pass; k... |
| `3429e51` | `8dee346` | Phase 3G.2: time in a role whose kind of work is unclear is named as s... |
| `e070666` | `fe30293` | Phase 3G.2: a thin profile's hint names one unshown skill in the singu... |
| `3737077` | `e961229` | Phase 3G.2 docs: corrections (scheduling senses, experience kinds, thi... |
