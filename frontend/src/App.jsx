import { useEffect, useState } from "react";

import "./App.css";

import AppLayout from "./components/layout/AppLayout";
import { activeNavItem, pageTitle } from "./components/layout/navigation";

import {
  apiRequest,
  getErrorMessage,
  isHttpStatus,
} from "./api";

import DashboardPage from "./pages/DashboardPage";
import DiscoverJobsPage from "./pages/DiscoverJobsPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import InterviewsPage from "./pages/InterviewsPage";
import ProfilePage from "./pages/ProfilePage";
import JobDetailsPage from "./pages/JobDetailsPage";
import { confirmLeave } from "./unsavedChanges";

const BACK_LABELS = {
  discover: "← Back to Discover Jobs",
  applications: "← Back to Applications",
  dashboard: "← Back to Dashboard",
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

  // Navigation asks first if a page has unsaved edits.
  const navigate = (page) => {
    if (page !== activePage && !confirmLeave()) {
      return;
    }

    setActivePage(page);
  };

  const refresh = () => {
    if (!confirmLeave()) {
      return;
    }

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

  const openJobDetails = (job, origin) => {
    setSelectedJob(job);
    setDetailsOrigin(origin);
    setActivePage("job-details");
  };

  const moveJobToApplications = async (job) => {
    try {
      await apiRequest(
        `/discovered-jobs/${job.id}/apply`,
        { method: "POST" }
      );
    } catch (error) {
      // 409 = already in Applications: still go there.
      if (!isHttpStatus(error, 409)) {
        alert(getErrorMessage(error));
        return;
      }
    }

    setSelectedJob(null);
    setActivePage("applications");
  };

  const renderPage = () => {
    switch (activePage) {
      case "discover":
        return (
          <DiscoverJobsPage
            onViewJob={(job) =>
              openJobDetails(job, "discover")
            }
          />
        );

      case "job-details":
        return (
          <JobDetailsPage
            job={selectedJob}
            backLabel={BACK_LABELS[detailsOrigin] || BACK_LABELS.discover}
            onBack={() =>
              setActivePage(detailsOrigin)
            }
            onMoveToApplications={
              detailsOrigin === "applications"
                ? undefined
                : moveJobToApplications
            }
          />
        );

      case "applications":
        return (
          <ApplicationsPage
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
        return <InterviewsPage />;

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
        {renderPage()}
      </div>
    </AppLayout>
  );
}

export default App;
