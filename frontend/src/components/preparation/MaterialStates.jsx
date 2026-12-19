// Phase 3G.1: the state of written material at a glance (temporary, saved,
// outdated, affected by privacy changes). The full explanation of each is
// shown beside it; these chips only name the state.
function MaterialStates({ states }) {
  if (!states?.length) return null;
  return (
    <ul className="material-states" aria-label="State of this text">
      {states.map((state) => (
        <li key={state.key} className={`status-badge tone-${state.tone}`}>
          {state.text}
        </li>
      ))}
    </ul>
  );
}

export default MaterialStates;
