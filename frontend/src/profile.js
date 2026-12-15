// Helpers for showing the candidate profile.

export const CONTACT_FIELDS = [
  { key: "email", label: "Email" },
  { key: "phone", label: "Phone" },
  { key: "linkedin_url", label: "LinkedIn" },
  { key: "github_url", label: "GitHub" },
  { key: "portfolio_url", label: "Portfolio" },
];

const FIELD_LABELS = {
  name: "name",
  education: "education",
  career_goal: "career goal",
  skills: "skills",
  experience: "experience",
  projects: "projects",
  email: "email",
  phone: "phone",
  linkedin_url: "LinkedIn",
  github_url: "GitHub",
  portfolio_url: "portfolio",
};

// Only real web links become clickable (never "javascript:" etc.).
export function safeLink(value) {
  if (typeof value !== "string") {
    return null;
  }

  try {
    const url = new URL(value);

    return url.protocol === "https:" || url.protocol === "http:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

// Message after a re-upload that kept some saved details.
export function keptFieldsMessage(keptFields) {
  if (!Array.isArray(keptFields) || keptFields.length === 0) {
    return "";
  }

  const names = keptFields.map((field) => FIELD_LABELS[field] || field);

  return (
    "Your new resume did not include: " +
    names.join(", ") +
    ". Your previously saved values were kept."
  );
}
