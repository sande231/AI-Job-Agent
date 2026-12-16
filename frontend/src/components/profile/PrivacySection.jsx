import { Database, EyeOff, HardDrive, Sparkles } from "lucide-react";

import { PRIVACY_FACTS } from "../../profileWorkspace";

function PrivacySection() {
  return (
    <section className="profile-section-card" aria-labelledby="privacy-title">
      <header className="profile-section-header">
        <div>
          <h2 id="privacy-title" className="profile-section-title" tabIndex={-1}>
            Privacy & data use
          </h2>
          <p>Where your information is kept and when anything is sent to the AI service.</p>
        </div>
      </header>

      <div className="profile-privacy-grid">
        <div className="profile-privacy-card">
          <h3 className="profile-block-title">
            <Database size={16} aria-hidden="true" /> Stored by the app on this computer
          </h3>
          <ul>{PRIVACY_FACTS.stored.map((line) => <li key={line}>{line}</li>)}</ul>
        </div>
        <div className="profile-privacy-card">
          <h3 className="profile-block-title">
            <HardDrive size={16} aria-hidden="true" /> Stored in this browser
          </h3>
          <ul>{PRIVACY_FACTS.browser.map((line) => <li key={line}>{line}</li>)}</ul>
        </div>
        <div className="profile-privacy-card is-ai">
          <h3 className="profile-block-title">
            <Sparkles size={16} aria-hidden="true" /> Sent to the AI service - only when you start an AI action
          </h3>
          <ul>{PRIVACY_FACTS.sent.map((line) => <li key={line}>{line}</li>)}</ul>
          <p className="profile-field-help">Actions that use AI (each asks or is started by you, and uses AI credits):</p>
          <ul>{PRIVACY_FACTS.aiActions.map((line) => <li key={line}>{line}</li>)}</ul>
          <p className="profile-field-help">Opening pages, saving your profile and uploading a resume never use AI - the resume is read on this computer.</p>
        </div>
        <div className="profile-privacy-card">
          <h3 className="profile-block-title">
            <EyeOff size={16} aria-hidden="true" /> Never sent to the AI
          </h3>
          <ul>{PRIVACY_FACTS.never.map((line) => <li key={line}>{line}</li>)}</ul>
        </div>
      </div>

      <p className="profile-field-help">
        Your contact details are used only to fill in application forms on your own screen. Nothing is submitted for you, and no
        emails are sent without your settings allowing it. To remove the resume text, use Remove in the Resume section.
      </p>
    </section>
  );
}

export default PrivacySection;
