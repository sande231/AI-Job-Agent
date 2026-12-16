import { AlertCircle, ArrowLeft, ArrowRight, BellRing, CalendarClock, ExternalLink, FileText, ListChecks, MapPin, Play, Search, Video } from "lucide-react";

import { formatDayLabel, formatWhen, originalZoneText, outcomeLabel, reminderInfo, relativeText, roundMoment, safeMeetingLink, typeLabel, hasPassed } from "../../interviews";
import { PREP_SECTIONS, RESEARCH_PROMPTS, questionStats, prepNextSteps, requirementLines, skillsInDescription } from "../../interviewPrep";
import { initials } from "../../ui";
import Button from "../ui/Button";
import CopyButton from "../ui/CopyButton";
import StatusBadge from "../ui/StatusBadge";
import PrepSection from "../preparation/PrepSection";

// ---------------------------------------------------------------- header

export function InterviewPrepHeader({ application, round, rounds, onRound, now, onBack, progress }) {
  const moment = round ? roundMoment(round) : null;
  const original = originalZoneText(moment);
  const choices = (rounds || []).filter((item) => item.state !== "cancelled" || item.id === round?.id);

  return (
    <header className="prep-header">
      <Button variant="ghost" size="sm" icon={ArrowLeft} onClick={onBack} className="prep-back">
        Back to Interviews
      </Button>
      <div className="prep-header-main">
        <span className="company-mark prep-company-mark" aria-hidden="true">
          {initials(application.company || application.title)}
        </span>
        <div className="prep-header-text">
          <p className="prep-eyebrow">Interview preparation</p>
          <h1 className="prep-title">{application.title || "Untitled position"}</h1>
          <p className="prep-company">{application.company || "Company not provided"}</p>
          <ul className="prep-facts" aria-label="Interview facts">
            <li>
              <StatusBadge status={application.status} />
            </li>
            <li>
              <CalendarClock size={14} aria-hidden="true" />
              {round ? formatWhen(moment, now) : "No interview details yet"}
              {round && moment && !moment.invalid && round.state === "scheduled" && !hasPassed(moment, now) ? ` (${relativeText(moment, now)})` : ""}
            </li>
            {original && <li>Entered as {original}</li>}
            {round && <li>{typeLabel(round.interview_type)}</li>}
            {application.job_url && (
              <li>
                <a href={application.job_url} target="_blank" rel="noopener noreferrer" className="prep-posting-link">
                  Original posting
                  <ExternalLink size={14} aria-hidden="true" />
                  <span className="sr-only">(opens the employer&apos;s site in a new tab)</span>
                </a>
              </li>
            )}
          </ul>
        </div>
        {choices.length > 1 && (
          <div className="prep-header-actions">
            <label className="iq-round-select">
              <span className="field-label">Interview round</span>
              <select className="field-input" value={round?.id || ""} aria-describedby="iq-round-chosen" onChange={(event) => onRound(Number(event.target.value))}>
                {choices.map((item) => (
                  <option key={item.id} value={item.id}>
                    {roundOptionText(item, now)}
                  </option>
                ))}
              </select>
              {round && (
                <span id="iq-round-chosen" className="field-hint iq-round-chosen">
                  {round.round_label ? `${round.round_label} · ` : ""}
                  {formatWhen(roundMoment(round), now)}
                  {round.state === "cancelled" ? " · cancelled" : ""}
                </span>
              )}
            </label>
          </div>
        )}
      </div>
      {progress}
    </header>
  );
}

// Short enough for a phone's select; the full name and time are shown
// below it.
function roundOptionText(item, now) {
  const moment = roundMoment(item);
  const day = moment && !moment.invalid ? formatDayLabel(moment.date, now) : "no date";
  return `Round ${item.round_number} · ${day}${item.state === "cancelled" ? " (cancelled)" : ""}`;
}

// ---------------------------------------------------------------- overview

export function OverviewSection({ data, round, now, onOpen, onPractice }) {
  const stats = questionStats(data.questions);
  const steps = prepNextSteps({ checklist: data.checklist, questions: data.questions, round });
  const link = safeMeetingLink(round?.meeting_link);
  const reminder = round ? reminderInfo({ moment: roundMoment(round), reminders: data.reminders }, data.email_reminders?.enabled) : null;

  return (
    <PrepSection id="overview" title="Overview" description="Where your preparation stands, from what you have saved. Opening this workspace changes nothing and uses no AI.">
      <div className="iq-overview-grid">
        <div className="iq-overview-card">
          <h3 className="prep-block-title">
            <CalendarClock size={16} aria-hidden="true" /> The interview
          </h3>
          {round ? (
            <dl className="app-facts">
              <div className="app-fact">
                <dt>When</dt>
                <dd>{formatWhen(roundMoment(round), now)}</dd>
              </div>
              <div className="app-fact">
                <dt>Type</dt>
                <dd>{typeLabel(round.interview_type)}</dd>
              </div>
              <div className="app-fact">
                <dt>Where</dt>
                <dd>
                  {link ? (
                    <span className="iv-link">
                      <Video size={14} aria-hidden="true" /> Meeting link saved <CopyButton text={link} label="Copy link" />
                    </span>
                  ) : round.location ? (
                    <span>
                      <MapPin size={14} aria-hidden="true" /> {round.location}
                    </span>
                  ) : (
                    <span className="detail-muted">Not added</span>
                  )}
                </dd>
              </div>
              <div className="app-fact">
                <dt>Outcome</dt>
                <dd>{round.outcome ? outcomeLabel(round.outcome) : round.state === "cancelled" ? "Cancelled" : "Not recorded"}</dd>
              </div>
            </dl>
          ) : (
            <p className="detail-muted">No interview details saved yet. Add them on the Interviews page; you can still prepare here.</p>
          )}
          {reminder && (
            <p className="iq-reminder">
              <BellRing size={14} aria-hidden="true" /> {reminder.text}
            </p>
          )}
        </div>

        <div className="iq-overview-card">
          <h3 className="prep-block-title">
            <ListChecks size={16} aria-hidden="true" /> Practice questions
          </h3>
          <p className="iq-big">
            {stats.answered} <span>of {stats.total} answered</span>
          </p>
          <p className="detail-muted">
            {stats.practiced} practiced{stats.fromAi ? ` · ${stats.fromAi} suggested by AI` : ""}
          </p>
          {stats.total > 0 && (
            <Button variant="secondary" size="sm" icon={Play} onClick={() => onPractice("all")}>
              Start practice
            </Button>
          )}
        </div>
      </div>

      <div className="iq-next">
        <h3 className="prep-block-title">Next steps</h3>
        {steps.length ? (
          <ol className="iq-next-list">
            {steps.map((step) => (
              <li key={step.text}>
                <span>{step.text}</span>
                <Button variant="ghost" size="sm" icon={ArrowRight} onClick={() => (step.section === "practice" ? onPractice("unpracticed") : onOpen(step.section))}>
                  Go
                  <span className="sr-only"> to {PREP_SECTIONS.find((section) => section.id === step.section)?.label || "practice"}</span>
                </Button>
              </li>
            ))}
          </ol>
        ) : (
          <p className="detail-muted">Everything on your list is done. Good luck!</p>
        )}
      </div>

      <aside className="prep-cost-note" aria-label="AI credits">
        Free: the checklist, common practice questions, your own questions and answers, practice mode and notes. Uses AI credits (asks first): suggested practice questions and the optional thank-you draft.
      </aside>
    </PrepSection>
  );
}

// ---------------------------------------------------------------- research

export function ResearchSection({ application, onViewAnalysis, children }) {
  const lines = requirementLines(application.description);

  return (
    <PrepSection
      id="research"
      title="Job & company research"
      description="What the job asks for, quoted from the saved description, and what to look up about the company. No company facts are fetched or made up."
      actions={
        onViewAnalysis && application.analysis_job_id ? (
          <Button variant="secondary" size="sm" icon={ExternalLink} onClick={onViewAnalysis}>
            Full job analysis
          </Button>
        ) : null
      }
    >
      <div className="prep-review-block">
        <h3 className="prep-block-title">
          <FileText size={16} aria-hidden="true" /> Requirements and duties (from the job description)
        </h3>
        {lines.length ? (
          <ul className="prep-bullets">
            {lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        ) : (
          <p className="detail-muted">{application.description ? "No requirement lines could be picked out. Read the full description below." : "No job description is saved for this application."}</p>
        )}
        {application.description && (
          <details className="iq-description">
            <summary>Full job description</summary>
            <p className="iv-pre">{application.description}</p>
          </details>
        )}
      </div>

      <div className="prep-review-block">
        <h3 className="prep-block-title">
          <Search size={16} aria-hidden="true" /> What to look up
        </h3>
        <ul className="iq-research">
          {RESEARCH_PROMPTS.map((prompt) => (
            <li key={prompt.id}>
              <strong>{prompt.label}</strong>
              <span className="detail-muted">{prompt.hint}</span>
            </li>
          ))}
        </ul>
        <p className="detail-muted">Write what you find in Notes &amp; follow-up. It stays in this app and is never sent to the AI.</p>
      </div>
      {children}
    </PrepSection>
  );
}

// Skills from the profile that the description mentions (exact words).
export function SkillsInJob({ profile, description }) {
  const found = skillsInDescription(profile?.skills, description);
  return (
    <div className="prep-review-block">
      <h3 className="prep-block-title">
        <ListChecks size={16} aria-hidden="true" /> Your skills mentioned in this job
      </h3>
      {!profile ? (
        <p className="detail-muted">No profile saved yet.</p>
      ) : found.length ? (
        <ul className="iq-skills">
          {found.map((skill) => (
            <li key={skill} className="skill-chip tone-success">
              {skill}
            </li>
          ))}
        </ul>
      ) : (
        <p className="detail-muted">None of your saved skills appear word for word in the description. That does not mean they are not relevant.</p>
      )}
      <p className="detail-muted">Prepare one real example for each skill you expect to be asked about.</p>
    </div>
  );
}

// ---------------------------------------------------------------- checklist

export function InterviewChecklist({ checklist, editable, error, onSet, onOpen }) {
  const values = checklist.checklist || {};

  return (
    <PrepSection id="checklist" title="Interview checklist" description="Tick items yourself as you finish them. This is your preparation only - it never changes the interview or the application.">
      {error && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" /> {error} The checklist was reloaded.
        </p>
      )}
      <ul className="prep-checklist-list">
        {checklist.items.map((item) => {
          const value = values[item.id];
          const id = `iv-check-${item.id}`;
          const notApplicable = value === "not_applicable";
          const target = PREP_SECTIONS.find((section) => section.id === item.section && section.id !== "overview");
          return (
            <li key={item.id} className={`prep-check${notApplicable ? " is-na" : ""}${value === "done" ? " is-done" : ""}`}>
              <input id={id} type="checkbox" checked={value === "done"} disabled={!editable || notApplicable} onChange={(event) => onSet(item.id, event.target.checked ? "done" : "todo")} />
              <div className="prep-check-text">
                <label htmlFor={id}>
                  {item.label}
                  {item.optional && <span className="prep-check-optional"> (if needed)</span>}
                </label>
                {notApplicable && <span className="prep-check-state">Not applicable</span>}
                {target && (
                  <button type="button" className="link-button iq-check-link" onClick={() => onOpen(target.id)}>
                    Open {target.label}
                  </button>
                )}
              </div>
              {item.optional && editable && (
                <button type="button" className="link-button prep-check-na" aria-pressed={notApplicable} onClick={() => onSet(item.id, notApplicable ? "todo" : "not_applicable")}>
                  {notApplicable ? "Needed after all" : "Not applicable"}
                  <span className="sr-only">: {item.label}</span>
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {!editable && <p className="prep-checklist-note">Read-only: this application is not submitted.</p>}
    </PrepSection>
  );
}
