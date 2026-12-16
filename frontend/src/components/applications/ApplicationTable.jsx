import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

import ApplicationTableRow from "./ApplicationTableRow";

const COLUMNS = [
  { key: "company", label: "Company", className: "col-company" },
  { key: "title", label: "Position", className: "col-title" },
  { key: "location", label: "Location", className: "col-location" },
  { key: "match", label: "Match", className: "col-match" },
  { key: "status", label: "Status", className: "col-status" },
  { key: "applied", label: "Applied", className: "col-applied" },
  { key: "deadline", label: "Deadline", className: "col-deadline" },
  { key: "interview", label: "Interview", className: "col-interview" },
  { key: null, label: "Next action", className: "col-next" },
];

function SortHeader({ column, sort, onSort }) {
  if (!column.key) {
    return (
      <th scope="col" className={column.className}>
        {column.label}
      </th>
    );
  }

  const active = sort.key === column.key;
  const Icon = active ? (sort.dir === "asc" ? ArrowUp : ArrowDown) : ArrowUpDown;

  return (
    <th scope="col" className={column.className} aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
      <button type="button" className={`sort-header${active ? " is-active" : ""}`} onClick={() => onSort(column.key)}>
        {column.label}
        <Icon size={14} aria-hidden="true" />
      </button>
    </th>
  );
}

// The table view. Columns that matter less drop out as the space gets
// narrower (container queries in applications.css); phones get the
// compact list instead of a table.
function ApplicationTable({ applications, sort, onSort, now, isPending, selectedId, onOpen, onMove, onDelete }) {
  return (
    <div className="app-table-wrap">
      <table className="app-table">
        <caption className="sr-only">Applications. Select a column header to sort; select a row to open its details.</caption>
        <thead>
          <tr>
            {COLUMNS.map((column) => (
              <SortHeader key={column.label} column={column} sort={sort} onSort={onSort} />
            ))}
            <th scope="col" className="col-menu">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {applications.map((application) => (
            <ApplicationTableRow
              key={application.id}
              application={application}
              now={now}
              busy={isPending(application.id)}
              selected={application.id === selectedId}
              onOpen={onOpen}
              onMove={onMove}
              onDelete={onDelete}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default ApplicationTable;
