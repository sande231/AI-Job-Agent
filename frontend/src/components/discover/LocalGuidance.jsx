import { CheckCircle2, ExternalLink, Info } from "lucide-react";

import Button from "../ui/Button";

const ALL_SHOWN_TEXT = "Every required skill the posting names is shown in your work, projects or studies.";
const GAP_ORDER = ["insufficient", "unknown_requirement", "related", "self_reported", "excluded", "preferred_missing", "evidence"];

function list(value) {
  return Array.isArray(value) ? value : [];
}

// Free guidance for one job (Phase 3F, backend services/job_explanation.py):
// skill gaps with practical next steps, your own projects worth
// highlighting, what to make clear in your resume, interview topics and
// questions for the employer. Worked out on the server from the match
// results - no AI, nothing sent, nothing changed. A suggested project is
// practice, never completed work.
// "Python (for Python or Java)": the skill of yours that meets a group,
// never the group's options as if you had them all (Phase 3G).
function shownText(gap) {
  const matched = list(gap.matched).filter((name) => typeof name === "string" && name);
  if (!matched.length || matched.join(" and ") === gap.text) return gap.text;
  return `${matched.join(" and ")} (for ${gap.text})`;
}

function LocalGuidance({ guidance, application = null, onOpenInterviews }) {
  if (!guidance || typeof guidance !== "object") {
    return null;
  }

  const gaps = list(guidance.skill_gaps)
    .filter((gap) => gap.kind !== "evidence")
    .sort((a, b) => GAP_ORDER.indexOf(a.kind) - GAP_ORDER.indexOf(b.kind));
  const shown = list(guidance.skill_gaps).filter((gap) => gap.kind === "evidence");
  const projects = guidance.projects || {};
  const highlight = list(projects.highlight);
  const expand = list(projects.expand);
  const practice = list(projects.new_project);
  const learning = list(projects.learning);
  const emphasis = list(guidance.resume_emphasis);
  const topics = list(guidance.interview?.topics);
  const questions = list(guidance.interview?.questions);
  const steps = list(guidance.next_steps);
  const hasInterview = application && application.interview_rounds > 0;
  // Phase 3G.2: supported skills and unresolved years of experience kept
  // apart - never "every requirement is shown" while the employer may still
  // need to confirm the experience the posting asks for.
  const status = guidance.requirements_status || null;
  const statusText = typeof status?.text === "string" ? status.text : "";
  const experienceOpen = Boolean(statusText) && (status.key === "experience_to_confirm" || status.key === "experience_gap");

  return (
    <div className="local-guidance">
      {steps.length > 0 && (
        <ol className="lg-steps" aria-label="Suggested next steps">
          {steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      )}

      <div className="lg-group">
        <h4 className="lm-subtitle">Requirements to work on</h4>
        {gaps.length === 0 ? (
          <p className="detail-muted">{statusText || ALL_SHOWN_TEXT}</p>
        ) : (
          <ul className="lg-list">
            {gaps.map((gap) => (
              <li key={`${gap.class}-${gap.text}`}>
                <span className="lg-item-head">
                  <strong>{gap.text}</strong>
                  <span className="lg-kind">
                    {gap.label}
                    {gap.class === "preferred" && !/preferred/i.test(gap.label || "") ? " · preferred" : ""}
                  </span>
                </span>
                <span className="lg-step">{gap.step}</span>
              </li>
            ))}
          </ul>
        )}
        {shown.length > 0 && (
          <p className="detail-muted">
            Already shown: {shown.map(shownText).join(", ")}. Be ready to explain how you used them.
          </p>
        )}
        {gaps.length > 0 && experienceOpen && (
          <p className="detail-notice tone-info lg-experience-note">
            <Info size={16} aria-hidden="true" />
            <span>{statusText}</span>
          </p>
        )}
      </div>

      {(highlight.length > 0 || expand.length > 0 || practice.length > 0 || learning.length > 0) && (
        <div className="lg-group">
          <h4 className="lm-subtitle">Your projects</h4>
          <ul className="lg-list">
            {highlight.map((item) => (
              <li key={`h-${item.project}`}>
                <span className="lg-item-head">
                  <strong>{item.project}</strong>
                  <span className="lg-kind">Worth highlighting</span>
                </span>
                <span className="lg-step">{item.text}</span>
              </li>
            ))}
            {expand.map((item) => (
              <li key={`e-${item.project}`}>
                <span className="lg-item-head">
                  <strong>{item.project}</strong>
                  <span className="lg-kind">Worth expanding</span>
                </span>
                <span className="lg-step">{item.text}</span>
              </li>
            ))}
            {practice.map((item) => (
              <li key={`p-${item.text}`}>
                <span className="lg-item-head">
                  <strong>New project idea</strong>
                  <span className="lg-kind">Suggested practice, not completed work</span>
                </span>
                <span className="lg-step">{item.text}</span>
              </li>
            ))}
            {learning.map((item) => (
              <li key={`l-${item.skill}`}>
                <span className="lg-item-head">
                  <strong>{item.skill}</strong>
                  <span className="lg-kind">Learning opportunity</span>
                </span>
                {item.text && <span className="lg-step">{item.text}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {emphasis.length > 0 && (
        <div className="lg-group">
          <h4 className="lm-subtitle">Make clear in your resume</h4>
          <ul className="lm-lines">
            {emphasis.map((item) => (
              <li key={item.text}>{item.text}</li>
            ))}
          </ul>
          <p className="detail-muted">Suggestions only: your resume is never changed by this app.</p>
        </div>
      )}

      {(topics.length > 0 || questions.length > 0) && (
        <div className="lg-group">
          <h4 className="lm-subtitle">Interview preparation</h4>
          {topics.length > 0 && (
            <ul className="lm-lines">
              {topics.map((topic) => (
                <li key={`${topic.kind}-${topic.topic}`}>
                  {topic.text}
                  {topic.covered && (
                    <span className="lg-covered">
                      <CheckCircle2 size={13} aria-hidden="true" /> Already in your practice questions
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
          {questions.length > 0 && (
            <>
              <p className="lg-label">Questions to ask the employer</p>
              <ul className="lm-lines">
                {questions.map((question) => (
                  <li key={question}>{question}</li>
                ))}
              </ul>
            </>
          )}
          {hasInterview && onOpenInterviews ? (
            <Button size="sm" variant="secondary" icon={ExternalLink} onClick={onOpenInterviews}>
              Open interview preparation
            </Button>
          ) : (
            <p className="detail-muted">
              {application
                ? "When an interview is scheduled for this application, prepare in Interviews. Nothing is created automatically."
                : "Nothing is created automatically: save the job to Applications, and add an interview there when you have one."}
            </p>
          )}
        </div>
      )}

      <p className="lm-footnote">Worked out on this server from the comparison above - no AI, nothing sent anywhere.</p>
    </div>
  );
}

export default LocalGuidance;
