import { TABS } from "../../discovery";

// Recommended / Live Results / Skipped, with counts (null = not loaded).
function DiscoveryTabs({ active, counts, onChange }) {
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
    <div className="discovery-tabs" role="tablist" aria-label="Job lists">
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
  );
}

export default DiscoveryTabs;
