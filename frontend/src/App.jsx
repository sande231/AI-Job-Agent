import { useState } from "react";

import "./App.css";

import Sidebar from "./components/Sidebar";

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

function App() {
  const [activePage, setActivePage] =
    useState("dashboard");

  const [selectedJob, setSelectedJob] =
    useState(null);

  // Where the job details page was opened from ("discover" or
  // "applications"), so "Back" returns there.
  const [detailsOrigin, setDetailsOrigin] =
    useState("discover");

  // Sidebar navigation asks first if a page has unsaved edits.
  const navigate = (page) => {
    if (page !== activePage && !confirmLeave()) {
      return;
    }

    setActivePage(page);
  };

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
            backLabel={
              detailsOrigin === "applications"
                ? "← Back to Applications"
                : "← Back to Discover Jobs"
            }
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
        return <DashboardPage />;
    }
  };

  return (
    <div className="app">
      <Sidebar
        activePage={activePage}
        setActivePage={navigate}
      />

      <div className="app-content">
        {renderPage()}
      </div>
    </div>
  );
}

export default App;
