import { SkeletonBlock } from "../ui/LoadingSkeleton";

// Placeholder with the dashboard's shape while it loads. Screen readers
// hear "Loading dashboard..." instead of the blocks.
function DashboardSkeleton() {
  return (
    <div className="dashboard" role="status" aria-busy="true">
      <span className="sr-only">Loading dashboard...</span>
      <div className="dash-header">
        <div className="skeleton-stack">
          <SkeletonBlock width={280} height={28} />
          <SkeletonBlock width={340} height={16} />
        </div>
      </div>
      <div className="metric-grid">
        {[0, 1, 2, 3].map((key) => (
          <div className="ui-stat-card" key={key}>
            <SkeletonBlock width="60%" height={14} />
            <SkeletonBlock width={64} height={32} />
            <SkeletonBlock width="80%" height={12} />
          </div>
        ))}
      </div>
      <div className="dash-grid">
        {[0, 1, 2, 3].map((key) => (
          <div className={`widget skeleton-widget ${key < 2 ? "span-6" : key === 2 ? "span-8" : "span-4"}`} key={key}>
            <div className="widget-body skeleton-stack">
              <SkeletonBlock width="40%" height={18} />
              <SkeletonBlock height={140} radius={12} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default DashboardSkeleton;
