import { fitItems } from "../preferences";

// Chips: "Location: Matches" / "Not confirmed" / "Conflicts".
// The reason is shown as small text, so it is readable on phones too.
function PreferenceFit({ fit }) {
  const items = fitItems(fit);

  if (items.length === 0) {
    return null;
  }

  return (
    <div className="preference-fit" aria-label="Fit with your job preferences">
      <ul>
        {items.map((item) => (
          <li key={item.key} className={`preference-fit-item ${item.status}`}>
            <span className="preference-fit-chip">
              {item.label}: <strong>{item.text}</strong>
            </span>
            {item.detail && <span className="preference-fit-detail">{item.detail}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default PreferenceFit;
