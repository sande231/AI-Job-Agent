import { UserRound } from "lucide-react";

import { initials } from "../../ui";

// Initials from the profile name; an icon when there is no name.
function Avatar({ name, size = 32, className = "" }) {
  const letters = initials(name);

  return (
    <span
      className={`avatar ${className}`.trim()}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.4) }}
      aria-hidden="true"
    >
      {letters || <UserRound size={Math.round(size * 0.55)} />}
    </span>
  );
}

export default Avatar;
