import { ArrowRight, Info, Lock } from "lucide-react";

import { canPrepare } from "../../preparation";
import JobDescription from "../discover/JobDescription";
import Button from "../ui/Button";
import Disclosure from "../ui/Disclosure";
import PrepSection from "./PrepSection";

const SECTION_HINTS = {
  personal: "Your contact details from the profile, ready to copy into the employer's form.",
  resume: "What the saved AI analysis found: matching and missing skills, strengths and gaps.",
  "cover-letter": "Write or generate a draft, edit it and keep every version.",
  answers: "Drafts for common questions such as \"Why this position?\" - edit, copy and save them.",
  private: "Work authorization, visa, salary and other questions only you answer. Never saved or sent.",
  documents: "Everything saved for this application: versions, restore, download.",
  final: "What is still open, then Mark as Applied once you have applied yourself.",
};

// Where to start, what is free and what is not, and the job description.
function OverviewSection({ application, sections, onOpen, checklist = null }) {
  const editable = canPrepare(application);
  const others = sections.filter((section) => section.id !== "overview");

  return (
    <PrepSection
      id="overview"
      title="Overview"
      description={
        editable
          ? "Prepare this application step by step. Nothing is submitted from here: you apply on the employer's site, then mark it as applied."
          : `This application is ${application.status}, so preparation is closed. Saved, non-sensitive information stays viewable here.`
      }
    >
      {!editable && (
        <p className="detail-notice tone-info">
          <Lock size={16} aria-hidden="true" />
          Read-only: editing and AI generation are only available while an application is Saved or Preparing.
        </p>
      )}

      {checklist}

      <div className="prep-overview-grid">
        <ul className="prep-step-list" aria-label="Sections">
          {others.map((section) => (
            <li key={section.id}>
              <button type="button" className="prep-step" onClick={() => onOpen(section.id)}>
                <span className="prep-step-text">
                  <span className="prep-step-title">{section.label}</span>
                  {(section.hint || SECTION_HINTS[section.id]) && <span className="prep-step-hint">{section.hint || SECTION_HINTS[section.id]}</span>}
                </span>
                <ArrowRight size={16} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>

        <aside className="prep-cost-note" aria-label="AI credits">
          <h3>
            <Info size={16} aria-hidden="true" /> AI credits
          </h3>
          <p>Opening this workspace, viewing, editing, copying and exporting are free.</p>
          <p>Only buttons marked &ldquo;Uses AI credits&rdquo; send a request to the AI, and only when you press them.</p>
        </aside>
      </div>

      <Disclosure title="Job description" summary={`${(application.description || "").length} characters saved`} headingLevel={3}>
        <JobDescription text={application.description || ""} />
      </Disclosure>

      {editable && (
        <p className="prep-footnote">
          Opening the employer&apos;s posting does not change the status. Use <strong>Mark as Applied</strong> on the Applications page after you submit.
        </p>
      )}
    </PrepSection>
  );
}

export function NextSectionButton({ sections, current, onOpen }) {
  const index = sections.findIndex((section) => section.id === current);
  const next = sections[index + 1];
  const previous = sections[index - 1];

  return (
    <div className="prep-pager">
      {previous ? (
        <Button variant="ghost" size="sm" onClick={() => onOpen(previous.id)}>
          Previous: {previous.label}
        </Button>
      ) : (
        <span />
      )}
      {next && (
        <Button variant="secondary" size="sm" icon={ArrowRight} onClick={() => onOpen(next.id)} className="prep-pager-next">
          Next: {next.label}
        </Button>
      )}
    </div>
  );
}

export default OverviewSection;
