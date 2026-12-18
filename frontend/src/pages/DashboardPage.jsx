import { Suspense, lazy, useEffect, useState } from "react";
import {
  AlertCircle,
  Briefcase,
  CalendarClock,
  ChartColumn,
  Gauge,
  ListChecks,
  Mail,
  Search,
  Sparkles,
  TrendingUp,
  Zap,
} from "lucide-react";

import { apiRequest, getErrorMessage } from "../api";
import DashboardSkeleton from "../components/dashboard/DashboardSkeleton";
import ProfileCompletenessWidget from "../components/dashboard/ProfileCompletenessWidget";
import QuickActions from "../components/dashboard/QuickActions";
import RecentApplications from "../components/dashboard/RecentApplications";
import TopJobs from "../components/dashboard/TopJobs";
import UpcomingInterviews from "../components/dashboard/UpcomingInterviews";
import Button from "../components/ui/Button";
import DashboardWidget from "../components/ui/DashboardWidget";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";
import StatCard from "../components/ui/StatCard";
import {
  applicationActivity,
  greeting,
  loadDashboardData,
  outcomeSummary,
  primaryMetrics,
  profileCompleteness,
  statusDistribution,
} from "../dashboardData";
import { remember } from "../pageMemory";
import { countLabel } from "../text";

// The charts (and Recharts) load only with the dashboard.
const PipelineChart = lazy(() => import("../components/dashboard/PipelineChart"));
const ActivityChart = lazy(() => import("../components/dashboard/ActivityChart"));

const METRIC_ICONS = {
  submitted: Briefcase,
  saved: ListChecks,
  interviews: CalendarClock,
  response: TrendingUp,
};

const PAGE_NAMES = {
  applications: "Open Applications",
  interviews: "Open Interviews",
};

const chartFallback = <SkeletonBlock height={200} radius={12} />;

function DashboardPage({ onNavigate = () => {}, onViewJob = () => {} }) {
  const [state, setState] = useState({ loading: true });
  const [checkingEmails, setCheckingEmails] = useState(false);
  const [emailResult, setEmailResult] = useState(null);

  // Read-only requests: /dashboard, /applications, /profile.
  useEffect(() => {
    let cancelled = false;

    loadDashboardData().then((data) => {
      if (!cancelled) {
        setState(data);
      }
    });

    return () => {
      cancelled = true;
    };
  }, []);

  const reload = async () => {
    setState((previous) => ({ ...previous, loading: true }));
    setState(await loadDashboardData());
  };

  // Unchanged behavior: only runs when the user clicks the button.
  const handleCheckRecruitingEmails = async () => {
    try {
      setCheckingEmails(true);
      setEmailResult(null);

      const result = await apiRequest("/emails/process", {
        method: "POST",
      });

      setEmailResult(result);

      // Statuses may have changed.
      await reload();
    } catch (err) {
      setEmailResult({
        error: getErrorMessage(err),
      });
    } finally {
      setCheckingEmails(false);
    }
  };

  if (state.loading && !state.dashboard) {
    return <DashboardSkeleton />;
  }

  if (!state.dashboard) {
    return (
      <div className="dashboard">
        <div className="widget dash-error">
          <EmptyState
            tone="error"
            icon={AlertCircle}
            title="Unable to load dashboard"
            description={state.error}
            action={
              <Button variant="primary" onClick={reload}>
                Try Again
              </Button>
            }
          />
        </div>
      </div>
    );
  }

  const { dashboard, applications, applicationsError, profile, profileMissing, profileError, emptyCompleteness } = state;
  const stats = dashboard.application_stats || {};
  const upcoming = Array.isArray(dashboard.upcoming_interviews) ? dashboard.upcoming_interviews : [];
  const hello = greeting(profile?.name);
  const metrics = primaryMetrics(stats, upcoming.length);
  const outcomes = outcomeSummary(stats);
  const distribution = statusDistribution(stats.by_status || dashboard.application_summary);
  const activity = applications ? applicationActivity(applications) : null;
  const reviewCount = dashboard.review_jobs_count ?? 0;

  return (
    <div className="dashboard" aria-busy={state.loading ? "true" : undefined}>
      <div className="dash-header">
        <div className="dash-header-text">
          <h1>{hello.title}</h1>
          <p>{hello.subtitle}</p>
        </div>
        <div className="dash-header-actions">
          <Button
            variant="secondary"
            icon={Mail}
            onClick={handleCheckRecruitingEmails}
            disabled={checkingEmails}
          >
            {checkingEmails ? "Checking emails..." : "Check recruiting emails"}
          </Button>
          <Button variant="primary" icon={Search} onClick={() => onNavigate("discover")}>
            Discover jobs
          </Button>
        </div>
      </div>

      {emailResult && (
        <div className={`dash-notice ${emailResult.error ? "is-error" : "is-success"}`} role="status">
          {emailResult.error ? (
            <p>{emailResult.error}</p>
          ) : (
            <>
              <p>
                <strong>Recruiting email check completed.</strong>{" "}
                {countLabel(emailResult.updated_applications, "application")} updated.
              </p>
              {emailResult.processed?.map((item, index) => (
                <p key={index}>
                  {item.company} — {item.title}: {item.old_status} → {item.new_status}
                </p>
              ))}
            </>
          )}
        </div>
      )}

      <section aria-label="Key numbers">
        <div className="metric-grid">
          {metrics.map((metric) => (
            <StatCard
              key={metric.key}
              icon={METRIC_ICONS[metric.key]}
              label={metric.label}
              value={metric.value}
              hint={metric.hint}
              tone={metric.tone}
              onClick={() => onNavigate(metric.page, { link: metric.link })}
              actionLabel={PAGE_NAMES[metric.page]}
            />
          ))}
        </div>

        <dl className="outcome-strip" aria-label="Other outcomes">
          {outcomes.map((item) => (
            <div key={item.key} className="outcome-item">
              <dt>{item.label}</dt>
              <dd>{item.value}</dd>
            </div>
          ))}
        </dl>
      </section>

      <div className="dash-grid">
        <DashboardWidget
          className="span-6 order-3"
          icon={ChartColumn}
          title="Application Pipeline"
          description={
            distribution.total > 0
              ? `${countLabel(distribution.total, "application")} by current status`
              : "Applications by current status"
          }
          actions={
            <Button variant="ghost" size="sm" onClick={() => onNavigate("applications")}>
              View all
            </Button>
          }
        >
          {distribution.total === 0 ? (
            <EmptyState
              compact
              icon={ChartColumn}
              title="No applications yet"
              description="Save a job from Discover Jobs to start your pipeline."
            />
          ) : (
            <Suspense fallback={chartFallback}>
              <PipelineChart
                rows={distribution.rows}
                onOpen={(entry) => onNavigate("applications", { link: entry?.status || entry?.payload?.status || null })}
              />
            </Suspense>
          )}
        </DashboardWidget>

        <DashboardWidget
          className="span-6 order-4"
          icon={TrendingUp}
          title="Application Activity"
          description="Applications marked as applied, by month"
        >
          {applicationsError ? (
            <EmptyState compact tone="error" icon={AlertCircle} title="Activity not available" description={applicationsError} />
          ) : !activity || activity.months.length === 0 ? (
            <EmptyState
              compact
              icon={TrendingUp}
              title="No applied dates yet"
              description="When you mark applications as applied, their dates build this chart. Nothing is estimated."
            />
          ) : (
            <>
              <Suspense fallback={chartFallback}>
                <ActivityChart months={activity.months} />
              </Suspense>
              <p className="chart-note">
                Based on the applied date of {countLabel(activity.dated, "application")}.
                {activity.undated > 0 &&
                  ` ${countLabel(activity.undated, "application")} without an applied date ${activity.undated === 1 ? "is" : "are"} not included.`}
                {activity.outsideRange > 0 && ` ${activity.outsideRange} older than 12 months not shown.`}
              </p>
            </>
          )}
        </DashboardWidget>

        {/* Two independent columns on wide screens (no stretched gaps);
            one column on smaller screens, ordered by priority. */}
        <div className="span-8 dash-stack">
          <DashboardWidget
            className="order-2"
            icon={Sparkles}
            title="Top Recommended Jobs"
            description={
              dashboard.matching
                ? `${countLabel(dashboard.recommended_jobs_count ?? 0, "recommended job")} · best match first · compared on this server, no AI`
                : reviewCount > 0
                  ? `Highest match scores · ${countLabel(reviewCount, "job")} to review`
                  : "Highest match scores from your saved analyses"
            }
            actions={
              <Button variant="ghost" size="sm" onClick={() => onNavigate("discover")}>
                Discover jobs
              </Button>
            }
          >
            <TopJobs jobs={dashboard.top_discovered_jobs} onViewJob={onViewJob} onDiscover={() => onNavigate("discover")} />
          </DashboardWidget>

          <DashboardWidget
            className="order-5"
            icon={Briefcase}
            title="Recent Applications"
            actions={
              <Button variant="ghost" size="sm" onClick={() => onNavigate("applications")}>
                View all
              </Button>
            }
          >
            <RecentApplications applications={dashboard.recent_applications} />
          </DashboardWidget>
        </div>

        <div className="span-4 dash-stack">
          <DashboardWidget
            className="order-1"
            icon={CalendarClock}
            title="Upcoming Interviews"
            description={upcoming.length > 0 ? countLabel(upcoming.length, "interview") + " scheduled" : undefined}
            actions={
              <Button variant="ghost" size="sm" onClick={() => onNavigate("interviews")}>
                View all
              </Button>
            }
          >
            <UpcomingInterviews interviews={upcoming} onOpen={() => onNavigate("interviews")} />
          </DashboardWidget>

          <DashboardWidget className="order-6" icon={Gauge} title="Profile Completeness">
            <ProfileCompletenessWidget
              completeness={profileCompleteness(profile || { completeness: emptyCompleteness })}
              missingProfile={profileMissing}
              error={profileError}
              onOpenProfile={(target) => {
                if (target) remember("profile:section", target);
                onNavigate("profile");
              }}
            />
          </DashboardWidget>

          <DashboardWidget className="order-7" icon={Zap} title="Quick Actions">
            <QuickActions onNavigate={onNavigate} />
          </DashboardWidget>
        </div>
      </div>
    </div>
  );
}

export default DashboardPage;
