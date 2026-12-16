// The frame of one workspace section: heading, short description, optional
// actions on the right, then the content.
function PrepSection({ id, title, description, actions, children }) {
  return (
    <section className="prep-section" aria-labelledby={`prep-${id}-title`} data-prep-section={id}>
      <div className="prep-section-head">
        <div>
          <h2 id={`prep-${id}-title`} className="prep-section-title" tabIndex={-1}>
            {title}
          </h2>
          {description && <p className="prep-section-description">{description}</p>}
        </div>
        {actions && <div className="prep-section-actions">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

export default PrepSection;
