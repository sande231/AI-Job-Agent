import { useId } from "react";

// A titled card. `actions` sits on the right of the title (e.g. a
// "View all" button). The section is labelled by its title for screen
// readers.
function DashboardWidget({ title, description, icon: Icon, actions, className = "", children }) {
  const titleId = useId();

  return (
    <section className={`widget ${className}`.trim()} aria-labelledby={titleId}>
      <header className="widget-header">
        <div className="widget-heading">
          {Icon && (
            <span className="widget-icon" aria-hidden="true">
              <Icon size={16} />
            </span>
          )}
          <div>
            <h2 id={titleId} className="widget-title">
              {title}
            </h2>
            {description && <p className="widget-description">{description}</p>}
          </div>
        </div>
        {actions && <div className="widget-actions">{actions}</div>}
      </header>
      <div className="widget-body">{children}</div>
    </section>
  );
}

export default DashboardWidget;
