import { Building2 } from "lucide-react";

import { initials } from "../../ui";

// Company initials (no external logos are fetched).
function CompanyMark({ company, size = "md" }) {
  const letters = initials(company);

  return (
    <span className={`company-mark is-${size}`} aria-hidden="true">
      {letters || <Building2 size={size === "lg" ? 22 : 16} />}
    </span>
  );
}

export default CompanyMark;
