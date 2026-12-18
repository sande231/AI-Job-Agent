import { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";

import { apiRequest, getErrorMessage, isHttpStatus } from "../api";
import ProfileOverview, { ProfileHeader } from "../components/profile/ProfileOverview";
import PrivacySection from "../components/profile/PrivacySection";
import ProfileSectionCard from "../components/profile/ProfileSectionCard";
import RecordsSection from "../components/profile/RecordsSection";
import ResumeReviewPanel from "../components/profile/ResumeReviewPanel";
import ResumeSection from "../components/profile/ResumeSection";
import SkillsSection from "../components/profile/SkillsSection";
import SummarySection from "../components/profile/SummarySection";
import PreparationNav from "../components/preparation/PreparationNav";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";
import { recall, remember } from "../pageMemory";
import { fetchEmptyCompleteness, isProfileConflict, withVersion } from "../profile";
import { PREFERENCE_USE, PROFILE_SECTIONS, sanitizeProfileSection } from "../profileWorkspace";
import { installBeforeUnload } from "../unsavedChanges";

// Resume understanding (Phase 3D) loads only when its section is first
// opened, so the rest of Profile & Resume stays as quick as before.
const EvidenceSection = lazy(() => import("../components/profile/EvidenceSection"));

installBeforeUnload();

// Which navigation entry a card's unsaved edits belong to.
const DIRTY_SECTION = { identity: "personal", job_preferences: "preferences" };

// Reads only - never calls the AI. 404 = no profile yet.
async function fetchProfileState(api) {
  try {
    const profile = await api("/profile");
    let review = null;
    if (profile?.pending_resume_import) {
      try {
        review = await api("/profile/resume-import");
      } catch (error) {
        if (!isHttpStatus(error, 404)) throw error;
      }
    }
    return { status: "ready", profile, review, error: "", emptyCompleteness: null };
  } catch (error) {
    if (isHttpStatus(error, 404)) {
      // No profile yet: still show the criteria (0 of 11), not "0 of 0".
      return { status: "ready", profile: null, review: null, error: "", emptyCompleteness: await fetchEmptyCompleteness(api) };
    }
    return { status: "error", profile: null, review: null, error: getErrorMessage(error) };
  }
}

function PageSkeleton() {
  return (
    <div className="prep-page profile-page" role="status" aria-busy="true">
      <span className="sr-only">Loading your profile...</span>
      <SkeletonBlock height={120} radius={12} />
      <div className="prep-layout">
        <SkeletonBlock height={360} radius={12} />
        <SkeletonBlock height={480} radius={12} />
      </div>
    </div>
  );
}

// Profile & Resume: a summary header, section navigation and one section
// at a time. Every section stays mounted (only hidden), so edits typed in
// one are kept while looking at another - in memory only, never in
// browser storage. Leaving with unsaved edits asks first.
function ProfilePage({ api = apiRequest }) {
  const [state, setState] = useState({ status: "loading", profile: null, review: null, error: "" });
  const [section, setSectionState] = useState(() => sanitizeProfileSection(recall("profile:section", "overview")));
  const [dirty, setDirty] = useState({});
  const [message, setMessage] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [reviewRound, setReviewRound] = useState(0);
  const [showResumeText, setShowResumeText] = useState(false);
  // Mounted on first open and then kept (its filters and tab survive switching sections).
  const [evidenceOpened, setEvidenceOpened] = useState(false);
  if (section === "evidence" && !evidenceOpened) setEvidenceOpened(true);
  const contentRef = useRef(null);
  const moved = useRef(false);

  useEffect(() => {
    let live = true;
    fetchProfileState(api).then((next) => live && setState(next));
    return () => {
      live = false;
    };
  }, [api]);

  // Returns the latest profile (cards use it to keep edits after a conflict).
  const loadProfile = useCallback(
    async ({ quiet = false } = {}) => {
      if (!quiet) setState((current) => ({ ...current, status: current.profile ? current.status : "loading" }));
      const next = await fetchProfileState(api);
      setState((current) => (next.status === "error" && current.profile ? { ...current, error: next.error } : next));
      return next.profile;
    },
    [api]
  );

  const onDirty = useCallback((id, value) => {
    const key = DIRTY_SECTION[id] || id;
    setDirty((current) => (Boolean(current[key]) === value ? current : { ...current, [key]: value }));
  }, []);

  const openSection = (id, { preview = false } = {}) => {
    setSectionState(remember("profile:section", sanitizeProfileSection(id)));
    if (preview) setShowResumeText(true);
    moved.current = true;
  };

  useEffect(() => {
    if (!moved.current) return;
    moved.current = false;
    const title = contentRef.current?.querySelector(`[data-profile-section="${section}"] .profile-section-title`);
    title?.focus({ preventScroll: true });
    contentRef.current?.scrollIntoView?.({ block: "start", behavior: "auto" });
  }, [section]);

  // version: the profile version the edit started from (see profile.js).
  const saveSection = async (name, body, version) => {
    const result = await api(withVersion(`/profile/sections/${name}`, version), { method: "PUT", body });
    setState((current) => ({ ...current, profile: result.profile }));
    return result;
  };

  const applyReview = async (decision, version) => {
    let result;
    try {
      result = await api(withVersion(`/profile/resume-import/${state.review.import_id}/apply`, version), { method: "POST", body: decision });
    } catch (err) {
      if (!isProfileConflict(err)) throw err;
      // Changed in another tab: show the differences again, based on the
      // latest profile. Nothing was applied.
      await loadProfile({ quiet: true });
      setReviewRound((n) => n + 1);
      setMessage("");
      setReviewError(`${getErrorMessage(err)} The differences below were checked again.`);
      return;
    }
    setState((current) => ({ ...current, profile: result.profile, review: null }));
    setReviewError("");
    setMessage(result.message);
  };

  const discardReview = async () => {
    const result = await api(`/profile/resume-import/${state.review.import_id}/discard`, { method: "POST" });
    setReviewError("");
    setMessage(result.message);
    await loadProfile({ quiet: true });
  };

  if (state.status === "loading" && !state.profile) return <PageSkeleton />;

  if (state.status === "error" && !state.profile) {
    return (
      <div className="prep-page profile-page">
        <EmptyState
          tone="error"
          icon={AlertCircle}
          title="Could not load your profile"
          description={`${state.error} Nothing was changed.`}
          action={
            <Button variant="primary" onClick={() => loadProfile()}>
              Try again
            </Button>
          }
        />
      </div>
    );
  }

  const { profile, review } = state;

  const marks = {};
  for (const item of PROFILE_SECTIONS) {
    if (dirty[item.id]) marks[item.id] = { tone: "warning", label: "Unsaved" };
  }
  // "info", not "warning": the navigation lists warning marks as unsaved edits.
  if (review && !marks.resume) marks.resume = { tone: "info", label: "Review" };
  for (const [id, column] of [["education", "education_entries"], ["experience", "experience_entries"], ["projects", "project_entries"], ["certifications", "certification_entries"]]) {
    if (!marks[id] && profile?.[column]?.length) marks[id] = { tone: "neutral", label: String(profile[column].length) };
  }
  if (!marks.skills && profile?.skills?.length) marks.skills = { tone: "neutral", label: String(profile.skills.length) };
  if (!marks.overview && profile?.completeness) marks.overview = { tone: "neutral", label: `${profile.completeness.percent}%` };

  const panel = (id, children) => (
    <div key={id} data-profile-section={id} hidden={section !== id}>
      {children}
    </div>
  );

  const common = { profile, onSave: saveSection, onReload: loadProfile, onDirty };

  return (
    <div className="prep-page profile-page">
      <ProfileHeader profile={profile} loading={state.status === "loading"} onOpen={openSection} />

      {state.error && state.profile && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" /> {state.error}
        </p>
      )}

      <div className="prep-layout profile-layout-2f">
        <PreparationNav sections={PROFILE_SECTIONS} current={section} onSelect={openSection} marks={marks} label="Profile sections" />
        <div className="prep-content profile-content" ref={contentRef}>
          {panel("overview", <ProfileOverview profile={profile} emptyCompleteness={state.emptyCompleteness} loading={state.status === "loading"} review={review} onOpen={openSection} />)}
          {panel("personal", <ProfileSectionCard section="identity" {...common} />)}
          {panel("summary", <SummarySection {...common} api={api} />)}
          {panel("education", <RecordsSection kind="education" {...common} />)}
          {panel("experience", <RecordsSection kind="experience" {...common} />)}
          {panel("projects", <RecordsSection kind="projects" {...common} />)}
          {panel("skills", <SkillsSection {...common} api={api} />)}
          {panel("certifications", <RecordsSection kind="certifications" {...common} />)}
          {panel("preferences", <ProfileSectionCard section="job_preferences" {...common} fieldNotes={PREFERENCE_USE} />)}
          {panel(
            "resume",
            <>
              {/* Result of the last review decision; cleared when another
                  resume action starts, so it never sits beside a newer one. */}
              {message && (
                <p className="profile-success" role="status">
                  {message}
                </p>
              )}
              {reviewError && (
                <div className="discovery-error" role="alert">
                  {reviewError}
                </div>
              )}
              {review && (
                <ResumeReviewPanel key={`${review.import_id}-${reviewRound}`} review={review} version={profile?.version} onApply={applyReview} onDiscard={discardReview} />
              )}
              <ResumeSection
                profile={profile}
                active={section === "resume"}
                reviewPending={Boolean(review)}
                showText={showResumeText}
                onShowText={setShowResumeText}
                api={api}
                onActivity={() => {
                  setMessage("");
                  setReviewError("");
                }}
                onUploaded={() => loadProfile({ quiet: true })}
                onChanged={(latest) => (latest ? setState((current) => ({ ...current, profile: latest })) : loadProfile({ quiet: true }))}
              />
            </>
          )}
          {panel(
            "evidence",
            evidenceOpened && (
              <Suspense fallback={<SkeletonBlock height={160} />}>
                <EvidenceSection
                  profile={profile}
                  active={section === "evidence"}
                  api={api}
                  onOpen={openSection}
                  onChanged={(latest) => (latest ? setState((current) => ({ ...current, profile: latest })) : loadProfile({ quiet: true }))}
                />
              </Suspense>
            )
          )}
          {panel("privacy", <PrivacySection />)}
        </div>
      </div>
    </div>
  );
}

export default ProfilePage;
