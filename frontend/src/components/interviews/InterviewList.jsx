import { useState } from "react";

import { groupItems, sortItems } from "../../interviews";
import { countLabel } from "../../text";
import Button from "../ui/Button";
import InterviewCard from "./InterviewCard";

const PAGE = 50;

// Grouped list: Today, Tomorrow, Upcoming, Past, Date not scheduled
// (and Cancelled when shown). With a sort other than date, one flat list.
// Long groups show 50 at a time.
function InterviewList({ items, sort, now, onOpen, onAction, isBusy }) {
  const [limits, setLimits] = useState({});
  const grouped = sort === "soonest";
  const groups = grouped ? groupItems(items, now) : [{ id: "all", label: "", items: sortItems(items, sort) }];

  return (
    <div className="iv-list">
      {groups.map((group) => {
        const limit = limits[group.id] || PAGE;
        const shown = group.items.slice(0, limit);
        const headingId = `iv-group-${group.id}`;
        return (
          <section key={group.id} className={`iv-group is-${group.id}`} aria-labelledby={group.label ? headingId : undefined} aria-label={group.label ? undefined : "Interviews"}>
            {group.label && (
              <h2 id={headingId} className="iv-group-title">
                {group.label}
                <span className="iv-group-count">{group.items.length}</span>
              </h2>
            )}
            <ul className="iv-group-items">
              {shown.map((item) => (
                <li key={item.key}>
                  <InterviewCard item={item} now={now} onOpen={onOpen} onAction={onAction} busy={isBusy(item)} />
                </li>
              ))}
            </ul>
            {group.items.length > shown.length && (
              <Button variant="ghost" size="sm" className="iv-more" onClick={() => setLimits((current) => ({ ...current, [group.id]: limit + PAGE }))}>
                Show {Math.min(PAGE, group.items.length - shown.length)} more ({countLabel(group.items.length - shown.length, "interview")} not shown)
              </Button>
            )}
          </section>
        );
      })}
    </div>
  );
}

export default InterviewList;
