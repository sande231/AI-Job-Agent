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

function App() {
  const [activePage, setActivePage] =
    useState("dashboard");

  const [selectedJob, setSelectedJob] =
    useState(null);

  const renderPage = () => {
    switch (activePage) {
      case "discover":
        return (
          <DiscoverJobsPage
            onViewJob={(job) => {
              setSelectedJob(job);
              setActivePage("job-details");
            }}
          />
        );

      case "job-details":
        return (
          <JobDetailsPage
            job={selectedJob}
            onBack={() =>
              setActivePage("discover")
            }
            onMoveToApplications={async (job) => {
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
            }}
          />
        );

      case "applications":
        return <ApplicationsPage />;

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
        setActivePage={setActivePage}
      />

      <div className="app-content">
        {renderPage()}
      </div>
    </div>
  );
}

export default App;
