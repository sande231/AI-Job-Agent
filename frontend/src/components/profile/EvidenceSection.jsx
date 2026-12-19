import { useCallback, useEffect, useId, useRef, useState } from "react";
import { AlertCircle, Check, ChevronDown, EyeOff, FileSearch, Plus, RotateCcw, Search, Undo2 } from "lucide-react";

import { apiRequest, getErrorMessage, isHttpStatus } from "../../api";
import {
  EVIDENCE_TABS,
  PROJECT_FILTERS,
  SKILL_FILTERS,
  TIMELINE_FILTERS,
  addState,
  certificationTone,
  educationTitle,
  evidenceStatusMessage,
  filterEvidenceSkills,
  filterProjects,
  filterTimeline,
  overlapText,
  overviewItems,
  repeatedText,
  exclusionBody,
  reviewBody,
  reviewKindLabel,
  rowDatesText,
  rowKindText,
  rowTitle,
  skillFilterCounts,
  skillSourceText,
  skillSummaryText,
  teamText,
  timelineFilterCounts,
  totalRows,
} from "../../evidence";
import { isProfileConflict, withVersion } from "../../profile";
import { monthLabel } from "../../profileWorkspace";
import { countLabel } from "../../text";
import Button from "../ui/Button";
import Disclosure from "../ui/Disclosure";
import EmptyState from "../ui/EmptyState";
import LoadingSkeleton from "../ui/LoadingSkeleton";


// Marks "nothing read yet" (a profile version is a number).
const NOT_LOADED = Symbol("not loaded");

// Skills shown before "Show all" (a long list stays quick to scan).
const FIRST_SKILLS = 40;

// ---------------------------------------------------------------- small parts

function FilterBar({ label, filters, value, counts, onChange }) {
  return (
    <div className="evidence-filters" role="group" aria-label={label}>
      {filters.map((item) => (
        <button
          key={item.id}
          type="button"
          className="evidence-filter"
          aria-pressed={value === item.id}
          onClick={() => onChange(item.id)}
        >
          {item.label}
          {counts && <span className="evidence-filter-count">{counts[item.id] ?? 0}</span>}
        </button>
      ))}
    </div>
  );
}

function AddButton({ item, busy, onAdd }) {
  const state = addState(item);
  if (state.canAdd) {
    return (
      <Button size="sm" icon={Plus} disabled={Boolean(busy)} onClick={() => onAdd(item.id)}>
        {busy === `add:${item.id}` ? "Adding..." : state.label}
      </Button>
    );
  }
  return state.label ? <span className="evidence-in-profile">{state.label}</span> : null;
}

function Quote({ children }) {
  return <blockquote className="evidence-quote">“{children}”</blockquote>;
}

// ---------------------------------------------------------------- skills

// Phase 3E: in a skill's evidence, "Ignore in matching" leaves out one
// item (other evidence still counts); "Leave out of matching" leaves out
// the whole skill. Both are undone the same way and change nothing in
// the resume or the profile.
function SkillRow({ skill, excluded = false, busy = "", onDecide, onExclude }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const repeated = repeatedText(skill);
  const canAct = Boolean(onDecide && onExclude);

  return (
    <li className="evidence-skill">
      <button type="button" className="evidence-skill-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen((value) => !value)}>
        <ChevronDown size={16} aria-hidden="true" className="evidence-chevron" />
        <span className="evidence-skill-name">{skill.name}</span>
        <span className={`evidence-support support-${skill.support}`}>{skill.support_label}</span>
        {excluded && <span className="evidence-support support-excluded">Excluded from matching</span>}
        {skillSummaryText(skill) && <span className="evidence-skill-summary">{skillSummaryText(skill)}</span>}
      </button>
      <div id={id} className="evidence-skill-body" hidden={!open}>
        {skill.evidence.length > 0 && (
          <>
            <h4 className="evidence-mini-title">Where your resume shows it</h4>
            <ul className="evidence-quotes">
              {skill.evidence.map((item) => (
                <li key={`${item.start}-${item.kind}`} className={item.decision === "ignored" ? "is-ignored" : undefined}>
                  <span className="evidence-quote-label">
                    {item.label}
                    {item.record ? ` - ${item.record}` : ""}
                    {item.decision === "ignored" && " · Ignored in matching and AI"}
                  </span>
                  <Quote>{item.quote}</Quote>
                  {item.section && <span className="evidence-quote-section">Section: {item.section}</span>}
                  {canAct && item.id && (
                    <span className="evidence-item-actions">
                      {item.decision === "ignored" ? (
                        <Button size="sm" variant="ghost" icon={Undo2} disabled={Boolean(busy)} onClick={() => onDecide(item.id, "undo")}>
                          Use in matching again
                        </Button>
                      ) : (
                        <Button size="sm" variant="ghost" icon={EyeOff} disabled={Boolean(busy)} onClick={() => onDecide(item.id, "ignored")}>
                          Ignore in matching
                        </Button>
                      )}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
        {skill.not_credited.length > 0 && (
          <>
            <h4 className="evidence-mini-title">Mentioned, but not counted as use</h4>
            <ul className="evidence-quotes is-muted">
              {skill.not_credited.map((item) => (
                <li key={`${item.start}-${item.reason}`}>
                  <span className="evidence-quote-label">{item.label}</span>
                  <Quote>{item.quote}</Quote>
                </li>
              ))}
            </ul>
          </>
        )}
        {!skill.evidence.length && !skill.not_credited.length && (
          <p className="profile-muted">This skill is in your profile, but your saved resume does not mention it.</p>
        )}
        <dl className="evidence-facts">
          <div>
            <dt>Time</dt>
            <dd>{skill.duration?.text || "Not stated"}</dd>
          </div>
          <div>
            <dt>Profile</dt>
            <dd>{skillSourceText(skill)}</dd>
          </div>
          {repeated && (
            <div>
              <dt>Repeated</dt>
              <dd>{repeated}</dd>
            </div>
          )}
          <div>
            <dt>Job matching</dt>
            <dd>{excluded ? "Left out - not used to match jobs and not sent to any AI feature." : "Used to match jobs."}</dd>
          </div>
        </dl>
        {canAct && (
          <div className="evidence-item-actions">
            <Button
              size="sm"
              variant="secondary"
              icon={excluded ? Undo2 : EyeOff}
              disabled={Boolean(busy)}
              onClick={() => onExclude(skill.name, excluded ? "restore" : "exclude")}
            >
              {excluded ? "Use this skill in matching again" : "Leave this skill out of matching"}
            </Button>
            <span className="profile-field-help">Your resume and profile are not changed. A skill left out of matching is also taken out of everything sent to the AI.</span>
          </div>
        )}
      </div>
    </li>
  );
}

// Skills left out of matching stay left out after the resume is removed
// (the choice is about a skill name, not resume text). Without a resume
// there is no skills list, so they are listed here to stay reversible.
function ExcludedSkills({ names = [], busy = "", onExclude }) {
  if (!names.length || !onExclude) return null;
  return (
    <div className="evidence-excluded-list">
      <h4 className="evidence-mini-title">Skills left out of job matching</h4>
      <ul>
        {names.map((name) => (
          <li key={name}>
            <span className="evidence-skill-name">{name}</span>
            <Button size="sm" variant="secondary" icon={Undo2} disabled={Boolean(busy)} onClick={() => onExclude(name, "restore")}>
              Use this skill in matching again
            </Button>
          </li>
        ))}
      </ul>
      <p className="profile-field-help">Your profile is not changed. These skills are also taken out of everything sent to the AI.</p>
    </div>
  );
}

function SkillsPanel({ evidence, exclusions = [], busy, onDecide, onExclude }) {
  const excludedKeys = new Set(exclusions.map((name) => String(name).toLowerCase()));
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [showAll, setShowAll] = useState(false);
  const skills = evidence.skills || [];
  const shown = filterEvidenceSkills(skills, filter, query);
  const visible = showAll ? shown : shown.slice(0, FIRST_SKILLS);

  if (!skills.length) {
    return <p className="profile-muted">No skills were found in your saved resume or profile yet.</p>;
  }

  return (
    <>
      <p className="profile-field-help">
        Each skill shows the exact words in your resume that support it. A skill only listed, only in a keyword list, or mentioned
        as an interest or plan is shown as such - it is not counted as use. No levels or ratings are given. Job matching uses
        this evidence: you can ignore one item, or leave a whole skill out of matching, and undo either at any time. The same
        choices apply to every AI feature (insights, cover letters, answers, practice questions and summaries): what you ignore
        or leave out is taken out before anything is sent, and the AI is not told what was taken out.
      </p>
      <FilterBar label="Show skills" filters={SKILL_FILTERS} value={filter} counts={skillFilterCounts(skills)} onChange={setFilter} />
      <label className="evidence-search">
        <Search size={16} aria-hidden="true" />
        <span className="sr-only">Find a skill</span>
        <input type="search" value={query} placeholder="Find a skill" onChange={(event) => setQuery(event.target.value)} />
      </label>
      {shown.length === 0 ? (
        <p className="profile-muted">No skills match.</p>
      ) : (
        <ul className="evidence-skill-list" aria-label="Skills and their evidence">
          {visible.map((skill) => (
            <SkillRow
              key={skill.id}
              skill={skill}
              excluded={excludedKeys.has(String(skill.name).toLowerCase())}
              busy={busy}
              onDecide={onDecide}
              onExclude={onExclude}
            />
          ))}
        </ul>
      )}
      {shown.length > visible.length && (
        <Button size="sm" variant="ghost" onClick={() => setShowAll(true)}>
          Show all {shown.length} skills
        </Button>
      )}
      {evidence.unrecognized_listed?.length > 0 && (
        <p className="profile-field-help">
          Listed but not in the skill list this app knows: {evidence.unrecognized_listed.join(", ")}. They stay in your resume as
          written.
        </p>
      )}
    </>
  );
}

// ---------------------------------------------------------------- timeline

function TimelinePanel({ evidence, busy, onAdd }) {
  const [filter, setFilter] = useState("all");
  const rows = evidence.timeline || [];
  const shown = filterTimeline(rows, filter);

  return (
    <>
      <FilterBar label="Show records" filters={TIMELINE_FILTERS} value={filter} counts={timelineFilterCounts(rows)} onChange={setFilter} />
      {rows.length === 0 ? (
        <p className="profile-muted">No work, internship, research or teaching records were found.</p>
      ) : shown.length === 0 ? (
        <p className="profile-muted">None of this kind.</p>
      ) : (
        <ol className="evidence-timeline" aria-label="Experience timeline, latest first">
          {shown.map((row) => (
            <li key={row.id} className={`evidence-row kind-${row.kind}`}>
              <div className="evidence-row-head">
                <div className="evidence-row-titles">
                  <h3 className="evidence-row-title">{rowTitle(row)}</h3>
                  <span className="evidence-row-kind">{rowKindText(row)}</span>
                </div>
                <AddButton item={row} busy={busy} onAdd={onAdd} />
              </div>
              <dl className="evidence-facts">
                <div>
                  <dt>{row.corrected ? "Dates in your profile" : "Dates as written"}</dt>
                  <dd>{rowDatesText(row)}</dd>
                </div>
                <div>
                  <dt>Duration</dt>
                  <dd>{row.duration_text || "Not calculated"}</dd>
                </div>
                {row.corrected && row.resume_dates_text && (
                  <div>
                    <dt>Resume says</dt>
                    <dd>{row.resume_dates_text}</dd>
                  </div>
                )}
              </dl>
              {row.source === "profile" && !row.quote && <p className="evidence-note">Only in your profile (not found in the saved resume).</p>}
              {row.flags?.filter((flag) => flag !== "overlap").length > 0 && (
                <p className="evidence-note tone-warning">
                  <AlertCircle size={14} aria-hidden="true" /> {row.flag_labels.filter((label) => !label.startsWith("Overlaps")).join("; ")}
                </p>
              )}
              {overlapText(row) && <p className="evidence-note">{overlapText(row)}</p>}
              {row.skills?.length > 0 && (
                <ul className="profile-tag-list" aria-label="Skills mentioned">
                  {row.skills.map((skill) => <li key={skill} className="profile-tag">{skill}</li>)}
                </ul>
              )}
            </li>
          ))}
        </ol>
      )}

      <h3 className="profile-block-title evidence-totals-title">Combined time</h3>
      <ul className="evidence-totals">
        {totalRows(evidence.totals).map((total) => (
          <li key={total.key} className={total.key === "total_work" ? "is-total" : ""}>
            <span className="evidence-total-label">{total.label}</span>
            <span className="evidence-total-value">{total.text}</span>
            <span className="evidence-total-note">
              {total.records}
              {total.note ? ` - ${total.note}` : ""}
            </span>
          </li>
        ))}
      </ul>
      <p className="profile-field-help">{evidence.totals?.explanation}</p>
    </>
  );
}

// ---------------------------------------------------------------- records

function ProjectsPanel({ evidence, busy, onAdd }) {
  const [filter, setFilter] = useState("all");
  const projects = evidence.projects || [];
  const shown = filterProjects(projects, filter);
  const counts = Object.fromEntries(PROJECT_FILTERS.map((item) => [item.id, filterProjects(projects, item.id).length]));

  return (
    <>
      <FilterBar label="Show projects" filters={PROJECT_FILTERS} value={filter} counts={counts} onChange={setFilter} />
      <p className="profile-field-help">Projects are not counted as work time. “Your part” is quoted only when the resume says what you did yourself.</p>
      {shown.length === 0 ? (
        <p className="profile-muted">{projects.length ? "None of this kind." : "No projects were found in your saved resume."}</p>
      ) : (
        <ul className="evidence-cards">
          {shown.map((project) => (
            <li key={project.id} className="evidence-card">
              <div className="evidence-row-head">
                <div className="evidence-row-titles">
                  <h3 className="evidence-row-title">{project.title || "Untitled project"}</h3>
                  <span className="evidence-row-kind">
                    {[project.category_label, teamText(project.team), project.dates_text].filter(Boolean).join(" · ")}
                  </span>
                </div>
                <AddButton item={project} busy={busy} onAdd={onAdd} />
              </div>
              {project.individual_contribution?.length > 0 && (
                <div className="evidence-block">
                  <span className="profile-record-label">Your part</span>
                  <ul className="profile-record-bullets">
                    {project.individual_contribution.map((line) => <li key={line}>{line}</li>)}
                  </ul>
                </div>
              )}
              {project.description && <p className="evidence-text">{project.description}</p>}
              {project.details?.length > 0 && (
                <ul className="profile-record-bullets">
                  {project.details.map((line, index) => <li key={index}>{line}</li>)}
                </ul>
              )}
              {project.technologies?.length > 0 && (
                <ul className="profile-tag-list" aria-label="Technologies you used">
                  {project.technologies.map((name) => <li key={name} className="profile-tag">{name}</li>)}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function EducationPanel({ evidence, busy, onAdd }) {
  const items = evidence.education || [];
  return (
    <>
      <p className="profile-field-help">
        Shown as written. “Expected” stays in progress, and coursework is not a degree. Nothing about your citizenship or work
        authorization is inferred from education.
      </p>
      {items.length === 0 ? (
        <p className="profile-muted">No education was found in your saved resume.</p>
      ) : (
        <ul className="evidence-cards">
          {items.map((item) => (
            <li key={item.id} className="evidence-card">
              <div className="evidence-row-head">
                <div className="evidence-row-titles">
                  <h3 className="evidence-row-title">{educationTitle(item)}</h3>
                  <span className="evidence-row-kind">{[item.institution, item.level_label].filter(Boolean).join(" · ")}</span>
                </div>
                <AddButton item={item} busy={busy} onAdd={onAdd} />
              </div>
              <dl className="evidence-facts">
                <div>
                  <dt>Status</dt>
                  <dd>{item.status_label || "Not stated"}</dd>
                </div>
                <div>
                  <dt>Dates as written</dt>
                  <dd>{item.dates_text || "No dates found"}</dd>
                </div>
                {item.minor && (
                  <div>
                    <dt>Minor</dt>
                    <dd>{item.minor}</dd>
                  </div>
                )}
                {item.gpa && (
                  <div>
                    <dt>GPA</dt>
                    <dd>{item.gpa}</dd>
                  </div>
                )}
              </dl>
              {item.coursework?.length > 0 && (
                <div className="evidence-block">
                  <span className="profile-record-label">Coursework</span>
                  <p className="evidence-text">{item.coursework.join("; ")}</p>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {evidence.languages?.length > 0 && (
        <div className="evidence-block">
          <h3 className="profile-block-title">Languages</h3>
          <ul className="profile-tag-list">
            {evidence.languages.map((name) => <li key={name} className="profile-tag">{name}</li>)}
          </ul>
        </div>
      )}
    </>
  );
}

function CertificationsPanel({ evidence, busy, onAdd }) {
  const items = evidence.certifications || [];
  return (
    <>
      <p className="profile-field-help">Only earned certifications can be added to your profile. Courses, exams being prepared and plans are shown but not counted as earned.</p>
      {items.length === 0 ? (
        <p className="profile-muted">No certifications or courses were found in your saved resume.</p>
      ) : (
        <ul className="evidence-cards">
          {items.map((item) => (
            <li key={item.id} className="evidence-card">
              <div className="evidence-row-head">
                <div className="evidence-row-titles">
                  <h3 className="evidence-row-title">{item.name}</h3>
                  <span className="evidence-row-kind">
                    <span className={`status-badge tone-${certificationTone(item.status)}`}>{item.status_label}</span>
                    {item.dates_text ? ` ${item.dates_text}` : ""}
                  </span>
                </div>
                <AddButton item={item} busy={busy} onAdd={onAdd} />
              </div>
              <Quote>{item.quote}</Quote>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// ---------------------------------------------------------------- review

function ReviewItem({ item, busy, onDecide, done }) {
  return (
    <li className="evidence-review-item">
      <div className="evidence-review-text">
        <span className="evidence-review-kind">{reviewKindLabel(item.kind)}</span>
        <strong className="profile-break">{item.text}</strong>
        {item.detail && <span className="profile-muted">{item.detail}</span>}
      </div>
      <div className="evidence-review-actions">
        {done ? (
          <Button size="sm" variant="ghost" icon={Undo2} disabled={Boolean(busy)} onClick={() => onDecide(item.id, "undo")}>
            Undo
          </Button>
        ) : (
          <>
            <Button size="sm" icon={Check} disabled={Boolean(busy)} onClick={() => onDecide(item.id, "confirmed")}>
              Looks right
            </Button>
            <Button size="sm" variant="ghost" icon={EyeOff} disabled={Boolean(busy)} onClick={() => onDecide(item.id, "ignored")}>
              Ignore
            </Button>
          </>
        )}
      </div>
    </li>
  );
}

function ReviewPanel({ evidence, busy, onDecide }) {
  const open = evidence.needs_review || [];
  const ignored = evidence.ignored || [];
  const confirmed = evidence.confirmed || [];
  return (
    <>
      <p className="profile-field-help">
        Things the app could not read with certainty. “Looks right” and “Ignore” only change this list: your profile stays as it
        is, and an ignored item does not come back when the same resume is read again.
      </p>
      {open.length === 0 ? (
        <p className="profile-muted">Nothing needs a look.</p>
      ) : (
        <ul className="evidence-review-list">
          {open.map((item) => <ReviewItem key={item.id} item={item} busy={busy} onDecide={onDecide} />)}
        </ul>
      )}
      {ignored.length > 0 && (
        <Disclosure title={`Ignored (${ignored.length})`} headingLevel={3}>
          <ul className="evidence-review-list">
            {ignored.map((item) => <ReviewItem key={item.id} item={item} busy={busy} onDecide={onDecide} done />)}
          </ul>
        </Disclosure>
      )}
      {confirmed.length > 0 && (
        <Disclosure title={`Marked as right (${confirmed.length})`} headingLevel={3}>
          <ul className="evidence-review-list">
            {confirmed.map((item) => <ReviewItem key={item.id} item={item} busy={busy} onDecide={onDecide} done />)}
          </ul>
        </Disclosure>
      )}
      {evidence.unknown_sections?.length > 0 && (
        <Disclosure title={`Sections not read into records (${evidence.unknown_sections.length})`} headingLevel={3}>
          {evidence.unknown_sections.map((section, index) => (
            <div key={`${section.heading}-${index}`} className="evidence-block">
              <span className="profile-record-label">{section.heading || "Untitled section"}</span>
              <ul className="profile-record-bullets">
                {section.lines.map((line, lineIndex) => <li key={lineIndex}>{line}</li>)}
              </ul>
            </div>
          ))}
        </Disclosure>
      )}
    </>
  );
}

// ---------------------------------------------------------------- section

function EvidenceTabs({ tab, onChange, counts }) {
  const refs = useRef({});
  const move = (event, index) => {
    const step = { ArrowRight: 1, ArrowLeft: -1, Home: -index, End: EVIDENCE_TABS.length - 1 - index }[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const next = EVIDENCE_TABS[(index + step + EVIDENCE_TABS.length) % EVIDENCE_TABS.length];
    onChange(next.id);
    refs.current[next.id]?.focus();
  };
  return (
    <div className="evidence-tabs" role="tablist" aria-label="Resume understanding">
      {EVIDENCE_TABS.map((item, index) => (
        <button
          key={item.id}
          ref={(node) => {
            refs.current[item.id] = node;
          }}
          type="button"
          role="tab"
          id={`evidence-tab-${item.id}`}
          aria-selected={tab === item.id}
          aria-controls={`evidence-panel-${item.id}`}
          tabIndex={tab === item.id ? 0 : -1}
          className="evidence-tab"
          onClick={() => onChange(item.id)}
          onKeyDown={(event) => move(event, index)}
        >
          {item.label}
          {counts[item.id] > 0 && <span className="evidence-filter-count">{counts[item.id]}</span>}
        </button>
      ))}
    </div>
  );
}

// Resume understanding (Phase 3D): what the saved resume shows, read on
// this computer when the section is opened. Nothing here calls the AI.
// Only "Add to profile" changes the profile, one record at a time.
function EvidenceSection({ profile, active, onChanged, onOpen, api = apiRequest, initialEvidence = null, initialTab = "skills" }) {
  const [state, setState] = useState(() => (initialEvidence ? { status: "ready", evidence: initialEvidence, error: "" } : { status: "idle", evidence: null, error: "" }));
  const [tab, setTab] = useState(initialTab);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState({ message: "", error: "" });
  // The profile version the shown reading belongs to (a new upload or
  // edit changes the version, and the section reads again when opened).
  const loadedFor = useRef(initialEvidence ? profile?.version : NOT_LOADED);
  const version = profile?.version;
  const hasProfile = Boolean(profile);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, status: current.evidence ? "refreshing" : "loading", error: "" }));
    try {
      const evidence = await api("/profile/evidence");
      setState({ status: "ready", evidence, error: "" });
    } catch (error) {
      if (isHttpStatus(error, 404)) setState({ status: "ready", evidence: null, error: "", noProfile: true });
      else setState((current) => ({ ...current, status: "error", error: getErrorMessage(error) }));
    }
  }, [api]);

  useEffect(() => {
    if (!active || !hasProfile || loadedFor.current === version) return;
    loadedFor.current = version;
    load();
  }, [active, hasProfile, version, load]);

  const post = async (key, path, body) => {
    setBusy(key);
    setNotice({ message: "", error: "" });
    try {
      const result = await api(withVersion(path, version), { method: "POST", body });
      loadedFor.current = result.profile?.version;
      setState({ status: "ready", evidence: result.evidence, error: "" });
      onChanged?.(result.profile);
      setNotice({ message: result.message || "Saved.", error: "" });
    } catch (error) {
      if (isProfileConflict(error)) {
        setNotice({ message: "", error: "Your profile changed in another tab or window. This view was refreshed - please try again." });
        onChanged?.(null);
      } else {
        setNotice({ message: "", error: getErrorMessage(error) });
      }
    } finally {
      setBusy("");
    }
  };

  const onAdd = (item) => post(`add:${item}`, "/profile/evidence/add", { item });
  const onDecide = (item, decision) => post(`review:${item}`, "/profile/evidence/review", reviewBody(item, decision));
  const onExclude = (skill, action) => post(`exclude:${skill}`, "/profile/matching/exclusions", exclusionBody(skill, action));

  const evidence = state.evidence;
  const header = (
    <header className="profile-section-header">
      <div>
        <h2 id="evidence-title" className="profile-section-title" tabIndex={-1}>
          Resume understanding
        </h2>
        <p>
          What your saved resume shows, with the exact words behind each item. Read on this computer - nothing here is sent to the AI
          service. Your profile changes only when you choose to add something.
        </p>
      </div>
      {evidence && (
        <Button size="sm" variant="ghost" icon={RotateCcw} disabled={state.status === "loading" || state.status === "refreshing"} onClick={load}>
          {state.status === "refreshing" ? "Reading..." : "Read again"}
        </Button>
      )}
    </header>
  );

  if (!profile || state.noProfile) {
    return (
      <section className="profile-section-card evidence-section" aria-labelledby="evidence-title">
        {header}
        <EmptyState
          icon={FileSearch}
          title="No resume to read yet"
          description="Upload a PDF resume in the Resume section. It is read on this computer, and this section then shows which skills, roles, projects and dates it contains."
          action={onOpen && <Button variant="primary" onClick={() => onOpen("resume")}>Go to Resume</Button>}
        />
      </section>
    );
  }

  if (!evidence) {
    return (
      <section className="profile-section-card evidence-section" aria-labelledby="evidence-title">
        {header}
        {state.status === "error" ? (
          <EmptyState tone="error" icon={AlertCircle} title="Could not read your resume" description={`${state.error} Nothing was changed.`} action={<Button onClick={load}>Try again</Button>} />
        ) : (
          <LoadingSkeleton label="Reading your saved resume..." lines={5} />
        )}
      </section>
    );
  }

  const statusMessage = evidenceStatusMessage(evidence);
  const counts = {
    skills: evidence.skills?.length || 0,
    experience: evidence.timeline?.length || 0,
    projects: evidence.projects?.length || 0,
    education: evidence.education?.length || 0,
    certifications: evidence.certifications?.length || 0,
    review: evidence.needs_review?.length || 0,
  };
  const panels = {
    skills: (
      <SkillsPanel evidence={evidence} exclusions={profile?.matching_exclusions || []} busy={busy} onDecide={onDecide} onExclude={onExclude} />
    ),
    experience: <TimelinePanel evidence={evidence} busy={busy} onAdd={onAdd} />,
    projects: <ProjectsPanel evidence={evidence} busy={busy} onAdd={onAdd} />,
    education: <EducationPanel evidence={evidence} busy={busy} onAdd={onAdd} />,
    certifications: <CertificationsPanel evidence={evidence} busy={busy} onAdd={onAdd} />,
    review: <ReviewPanel evidence={evidence} busy={busy} onDecide={onDecide} />,
  };

  return (
    <section className="profile-section-card evidence-section" aria-labelledby="evidence-title" aria-busy={state.status === "refreshing"}>
      {header}

      {notice.message && <p className="profile-success" role="status">{notice.message}</p>}
      {notice.error && <p className="discovery-error" role="alert">{notice.error}</p>}
      {state.status === "error" && <p className="discovery-error" role="alert">{state.error}</p>}

      {evidence.status === "no_resume" ? (
        <>
          <EmptyState
            icon={FileSearch}
            title="No resume to read yet"
            description={statusMessage}
            action={onOpen && <Button variant="primary" onClick={() => onOpen("resume")}>Go to Resume</Button>}
          />
          <ExcludedSkills names={profile?.matching_exclusions || []} busy={busy} onExclude={onExclude} />
        </>
      ) : (
        <>
          {statusMessage && (
            <div className="evidence-warning" role="note">
              <AlertCircle size={16} aria-hidden="true" />
              <div>
                <p>{statusMessage}</p>
                {onOpen && (
                  <div className="evidence-warning-actions">
                    <Button size="sm" onClick={() => onOpen("experience")}>Enter experience</Button>
                    <Button size="sm" onClick={() => onOpen("education")}>Enter education</Button>
                  </div>
                )}
              </div>
            </div>
          )}
          {evidence.reading_order === "uncertain" && (
            <p className="evidence-warning" role="note">
              <AlertCircle size={16} aria-hidden="true" /> Some lines may be out of order (the PDF may use columns). Check the records below
              against your resume.
            </p>
          )}

          <ul className="evidence-counts" aria-label="Overview">
            {overviewItems(evidence).map((item) => (
              <li key={item.key}>
                <span className="evidence-count-value">{item.value}</span>
                <span className="evidence-count-label">{item.label}</span>
              </li>
            ))}
          </ul>

          <EvidenceTabs tab={tab} onChange={setTab} counts={counts} />
          <div id={`evidence-panel-${tab}`} role="tabpanel" aria-labelledby={`evidence-tab-${tab}`} className="evidence-panel">
            {panels[tab]}
          </div>

          <p className="profile-field-help evidence-footnote">
            Read from your saved resume text ({countLabel(evidence.word_count, "word")}) with reading rules {evidence.rules_version}. Months are
            counted up to {monthLabel(evidence.reference_month) || evidence.reference_month}. Job matching on Discover and the Dashboard, and
            every AI feature, use this evidence without the items you ignored or the skills you left out.
          </p>
        </>
      )}
    </section>
  );
}

export default EvidenceSection;
