import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { TABS, overflowSides } from "../../discovery";

// Recommended / Live Results / Skipped, with counts (null = not loaded).
//
// Phase 3F (visual review item 1): in a narrow panel the row scrolls, so
// every tab stays reachable. Arrow buttons appear only on a side that
// hides tabs, and the active tab is always scrolled into view (also when
// it changes from the keyboard or from elsewhere on the page). The
// buttons are not tab stops: the arrow keys already move between tabs.
function DiscoveryTabs({ active, counts, onChange }) {
  const rowRef = useRef(null);
  const [sides, setSides] = useState({ before: false, after: false });

  const measure = useCallback(() => {
    const row = rowRef.current;
    if (row) {
      const next = overflowSides(row);
      setSides((current) => (current.before === next.before && current.after === next.after ? current : next));
    }
  }, []);

  useEffect(() => {
    const row = rowRef.current;
    if (!row) return undefined;
    measure();
    row.addEventListener("scroll", measure, { passive: true });
    // The row and each tab: a tab grows when its count arrives or the web
    // font loads, without the row itself changing size.
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    observer?.observe(row);
    for (const tab of row.children) observer?.observe(tab);
    document.fonts?.ready?.then(measure).catch(() => {});
    return () => {
      row.removeEventListener("scroll", measure);
      observer?.disconnect();
    };
  }, [measure]);

  useEffect(() => {
    const row = rowRef.current;
    const index = TABS.findIndex((tab) => tab.id === active);
    // The first and last tabs take the row to its ends (no half-scrolled
    // start); others are brought into view only as far as needed.
    if (row && index === 0) row.scrollLeft = 0;
    else if (row && index === TABS.length - 1) row.scrollLeft = row.scrollWidth;
    else row?.querySelector(`[data-tab="${active}"]`)?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    measure();
  }, [active, measure]);

  const scrollBy = (direction) => {
    const row = rowRef.current;
    row?.scrollBy?.({ left: direction * Math.max(row.clientWidth * 0.6, 80), behavior: "smooth" });
  };

  const onKeyDown = (event) => {
    const index = TABS.findIndex((tab) => tab.id === active);
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];

    if (step) {
      event.preventDefault();
      const next = TABS[(index + step + TABS.length) % TABS.length];
      onChange(next.id);
      event.currentTarget.parentElement.querySelector(`[data-tab="${next.id}"]`)?.focus();
    }
  };

  return (
    <div className={`discovery-tabs-wrap${sides.before ? " has-before" : ""}${sides.after ? " has-after" : ""}`}>
      {sides.before && (
        <button type="button" className="discovery-tabs-scroll is-before" tabIndex={-1} aria-label="Show earlier tabs" onClick={() => scrollBy(-1)}>
          <ChevronLeft size={16} aria-hidden="true" />
        </button>
      )}
      <div ref={rowRef} className="discovery-tabs" role="tablist" aria-label="Job lists">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            id={`discovery-tab-${tab.id}`}
            data-tab={tab.id}
            aria-selected={active === tab.id}
            aria-controls="discovery-results"
            tabIndex={active === tab.id ? 0 : -1}
            className={`discovery-tab${active === tab.id ? " is-active" : ""}`}
            onClick={() => onChange(tab.id)}
            onKeyDown={onKeyDown}
          >
            {tab.label}
            {counts[tab.id] !== null && counts[tab.id] !== undefined && (
              <span className="discovery-tab-count">{counts[tab.id]}</span>
            )}
          </button>
        ))}
      </div>
      {sides.after && (
        <button type="button" className="discovery-tabs-scroll is-after" tabIndex={-1} aria-label="Show more tabs" onClick={() => scrollBy(1)}>
          <ChevronRight size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export default DiscoveryTabs;
