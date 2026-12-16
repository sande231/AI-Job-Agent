import { Briefcase } from "lucide-react";

import { formatAppliedDate } from "../../dashboardData";
import EmptyState from "../ui/EmptyState";
import StatusBadge from "../ui/StatusBadge";

// The five most recent applications. A real table on wide screens; on
// phones each row becomes a small card (same markup, CSS only).
function RecentApplications({ applications }) {
  const list = Array.isArray(applications) ? applications.slice(0, 5) : [];

  if (list.length === 0) {
    return (
      <EmptyState
        compact
        icon={Briefcase}
        title="No applications yet"
        description="Move a discovered job to Applications to start tracking it."
      />
    );
  }

  return (
    <div className="data-table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th scope="col">Position</th>
            <th scope="col">Status</th>
            <th scope="col" className="is-numeric">Match</th>
            <th scope="col">Applied</th>
          </tr>
        </thead>
        <tbody>
          {list.map((application) => (
            <tr key={application.id}>
              <td data-label="Position">
                <span className="cell-title">{application.title}</span>
                <span className="cell-meta">{application.company}</span>
              </td>
              <td data-label="Status">
                <StatusBadge status={application.status} />
              </td>
              <td data-label="Match" className="is-numeric">
                {application.match_score !== null && application.match_score !== undefined
                  ? `${application.match_score}%`
                  : "—"}
              </td>
              <td data-label="Applied">
                {application.date_applied ? formatAppliedDate(application.date_applied) : "Not applied yet"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default RecentApplications;
