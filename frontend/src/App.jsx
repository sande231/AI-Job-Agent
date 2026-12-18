import { Suspense, lazy, useEffect, useState } from "react";

import "./App.css";

import AppLayout from "./components/layout/AppLayout";
import { activeNavItem, pageTitle } from "./components/layout/navigation";

import {
  apiRequest,
  isHttpStatus,
} from "./api";

import DashboardPage from "./pages/DashboardPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import { recall, remember, restoreScroll } from "./pageMemory";
import { confirmLeave } from "./unsavedChanges";
import LoadingSkeleton from "./components/ui/LoadingSkeleton";

// Loaded when first opened (keeps the first download small).
// Loaded when first opened (Phase 3E moved Discover, job details and
// preparation here, to keep the first download small).
const DiscoverJobsPage = lazy(() => import("./pages/DiscoverJobsPage"));
const JobDetailsPage = lazy(() => import("./pages/JobDetailsPage"));
const PreparationPage = lazy(() => import("./pages/PreparationPage"));
const InterviewsPage = lazy(() => import("./pages/InterviewsPage"));
const InterviewPrepPage = lazy(() => import("./pages/InterviewPrepPage"));
const ProfilePage = lazy(() => import("./pages/ProfilePage"));

const BACK_LABELS = {
  preparation: "Back to preparation",
  "interview-prep": "Back to interview preparation",
  discover: "Back to Discover Jobs",
  applications: "Back to Applications",
  dashboard: "Back to Dashboard",
};

function App() {
  const [activePage, setActivePage] =
    useState("dashboard");

  const [selectedJob, setSelectedJob] =
    useState(null);

  // Where the job details page was opened from ("discover",
  // "applications" or "dashboard"), so "Back" returns there.
  const [detailsOrigin, setDetailsOrigin] =
    useState("discover");

  // Bumped by the header's Refresh: the current page is mounted again,
  // so it reloads its data (each page loads on mount).
  const [refreshKey, setRefreshKey] = useState(0);

  // The name for the avatar and greeting ("" = no profile yet).
  const [profileName, setProfileName] = useState("");

  // A filter link for the Applications page (e.g. "submitted" from a
  // Dashboard card); see filtersForLink in applications.js.
  const [applicationsLink, setApplicationsLink] = useState(null);

  // The application open in the preparation workspace, and whether Back
  // should reopen its details drawer.
  const [preparation, setPreparation] = useState(null);

  // Navigation asks first if a page has unsaved edits.
  const navigate = (page, { link = null } = {}) => {
    if (page !== activePage && !confirmLeave()) {
      return;
    }

    setApplicationsLink(page === "applications" ? link : null);
    setActivePage(page);
  };

  // Opening the workspace changes nothing about the application.
  const openPreparation = (application, { fromDrawer = false } = {}) => {
    remember("scroll:applications", window.scrollY);
    if (fromDrawer) {
      remember("applications:reopen", application.id);
    }
    window.scrollTo(0, 0);
    setPreparation({ id: application.id });
    setActivePage("preparation");
  };

  // The interview preparation workspace ({ id, roundId }); the section is
  // kept in page memory so Back from job details returns to it.
  const [interviewPrep, setInterviewPrep] = useState(null);

  const openInterviewPrep = (application, { section = "overview", roundId = null } = {}) => {
    remember("scroll:interviews", window.scrollY);
    window.scrollTo(0, 0);
    remember(`interview-prep:${application.id}:section`, section);
    setInterviewPrep({ id: application.id, roundId });
    setActivePage("interview-prep");
  };

  // force: the workspace already asked about its unsaved changes.
  const closeInterviewPrep = ({ force = false } = {}) => {
    if (!force && !confirmLeave()) {
      return;
    }
    setActivePage("interviews");
    restoreScroll(recall("scroll:interviews", 0));
  };

  const closePreparation = () => {
    if (!confirmLeave()) {
      return;
    }
    setActivePage("applications");
    restoreScroll(recall("scroll:applications", 0));
  };

  const refresh = () => {
    if (!confirmLeave()) {
      return;
    }

    // A refresh keeps the filters chosen since, not the original link.
    setApplicationsLink(null);
    setRefreshKey((key) => key + 1);
  };

  // Re-read after every page change and refresh, so a name edited on the
  // Profile page shows up. 404 = no profile yet; on other errors the last
  // known name is kept (the connection indicator shows the problem).
  useEffect(() => {
    let cancelled = false;

    apiRequest("/profile")
      .then((profile) => {
        if (!cancelled) {
          setProfileName(typeof profile?.name === "string" ? profile.name.trim() : "");
        }
      })
      .catch((error) => {
        if (!cancelled && isHttpStatus(error, 404)) {
          setProfileName("");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [activePage, refreshKey]);

  // "Back" from the job details page returns to the same place on the
  // page it was opened from.
  const openJobDetails = (job, origin) => {
    remember(`scroll:${origin}`, window.scrollY);
    window.scrollTo(0, 0);
    setSelectedJob(job);
    setDetailsOrigin(origin);
    setActivePage("job-details");
  };

  const renderPage = () => {
    switch (activePage) {
      case "discover":
        return (
          <DiscoverJobsPage onNavigate={navigate} onOpenInterviewPrep={openInterviewPrep} />
        );

      case "job-details":
        return (
          <JobDetailsPage
            job={selectedJob}
            backLabel={BACK_LABELS[detailsOrigin] || BACK_LABELS.discover}
            onBack={() => {
              setActivePage(detailsOrigin);
              restoreScroll(recall(`scroll:${detailsOrigin}`, 0));
            }}
            allowSave={!["applications", "preparation", "interview-prep"].includes(detailsOrigin)}
            onNavigate={navigate}
            onOpenInterviewPrep={openInterviewPrep}
          />
        );

      case "preparation":
        return preparation ? (
          <PreparationPage
            applicationId={preparation.id}
            onBack={closePreparation}
            onNavigate={navigate}
            onViewAnalysis={(application) => openJobDetails({ id: application.analysis_job_id }, "preparation")}
          />
        ) : null;

      case "applications":
        return (
          <ApplicationsPage
            link={applicationsLink}
            onNavigate={navigate}
            onOpenPreparation={openPreparation}
            onViewAnalysis={(application) =>
              // The details page loads the saved job by id.
              openJobDetails(
                { id: application.analysis_job_id },
                "applications"
              )
            }
          />
        );

      case "interviews":
        return <InterviewsPage onOpenPreparation={openInterviewPrep} onNavigate={navigate} />;

      case "interview-prep":
        return interviewPrep ? (
          <InterviewPrepPage
            applicationId={interviewPrep.id}
            roundId={interviewPrep.roundId}
            onBack={closeInterviewPrep}
            onViewAnalysis={(application) => confirmLeave() && openJobDetails({ id: application.analysis_job_id }, "interview-prep")}
          />
        ) : null;

      case "profile":
        return <ProfilePage />;

      case "dashboard":
      default:
        return (
          <DashboardPage
            onNavigate={navigate}
            onViewJob={(job) => openJobDetails(job, "dashboard")}
          />
        );
    }
  };

  return (
    <AppLayout
      activeItem={activeNavItem(activePage, detailsOrigin)}
      title={pageTitle(activePage)}
      onNavigate={navigate}
      onRefresh={refresh}
      profileName={profileName}
    >
      <div key={`${activePage}-${refreshKey}`} className="page-frame">
        <Suspense fallback={<LoadingSkeleton label="Loading page..." lines={6} className="page-loading" />}>{renderPage()}</Suspense>
      </div>
    </AppLayout>
  );
}

export default App;
