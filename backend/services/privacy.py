"""
Remove personal contact details from resume text before it is sent to
an external AI service.

The AI only needs skills, education, experience and projects to match
jobs and draft answers. It never needs the candidate's name, address,
email, phone number or profile links, so those are removed.
"""

import re

from services.contact_extractor import (
    EMAIL_PATTERN,
    GITHUB_ANY_PATTERN,
    GITHUB_PAGES_ROOT_PATTERN,
    LINKEDIN_PATTERN,
    PHONE_PATTERN,
)


CONTACT_LINE_PLACEHOLDER = "[contact details removed]"
NAME_PLACEHOLDER = "[Candidate Name]"

# A "contact line" (email/phone, usually with the street address) is
# removed completely. Very long lines are only partly redacted, so a
# PDF that was extracted as one huge line is not wiped out.
MAX_CONTACT_LINE_LENGTH = 200

MIN_PRIVATE_VALUE_LENGTH = 3


def redact_personal_details(text, private_values=()):
    """
    Return text with personal details replaced by placeholders.

    - Lines with an email or phone number -> CONTACT_LINE_PLACEHOLDER
      (this also removes a street address on the same line).
    - LinkedIn / GitHub / github.io links -> [LinkedIn] / [GitHub] / [website]
    - Each value in private_values (e.g. the candidate's name or
      portfolio URL) -> a placeholder, case-insensitively.
    """
    if not text:
        return ""

    lines = []

    for line in text.splitlines():
        has_contact = (
            EMAIL_PATTERN.search(line)
            or PHONE_PATTERN.search(line)
        )

        if has_contact and len(line) <= MAX_CONTACT_LINE_LENGTH:
            lines.append(CONTACT_LINE_PLACEHOLDER)
        else:
            lines.append(line)

    text = "\n".join(lines)

    text = EMAIL_PATTERN.sub("[email]", text)
    text = PHONE_PATTERN.sub("[phone]", text)
    text = LINKEDIN_PATTERN.sub("[LinkedIn]", text)
    text = GITHUB_ANY_PATTERN.sub("[GitHub]", text)
    text = GITHUB_PAGES_ROOT_PATTERN.sub("[website]", text)

    # Longest first, so "https://janedoe.dev" is replaced before "janedoe".
    values = sorted(
        {
            value.strip()
            for value, _ in _labelled(private_values)
            if value and len(value.strip()) >= MIN_PRIVATE_VALUE_LENGTH
        },
        key=len,
        reverse=True,
    )

    placeholders = dict(_labelled(private_values))

    for value in values:
        # Whole words only: the name "Ann" must not change "Annual".
        text = re.sub(
            r"(?<!\w)" + re.escape(value) + r"(?!\w)",
            placeholders.get(value, "[removed]"),
            text,
            flags=re.IGNORECASE,
        )

    return text


def _labelled(private_values):
    """
    Accept either plain strings or (value, placeholder) pairs and
    return (value, placeholder) pairs.
    """
    for item in private_values or ():
        if isinstance(item, tuple):
            value, placeholder = item
        else:
            value, placeholder = item, "[removed]"

        if isinstance(value, str) and value.strip():
            yield value.strip(), placeholder


def private_values_for(profile):
    """The profile values that must never be sent to an AI service."""
    if not profile:
        return []

    name = (profile.get("name") or "").strip()
    values = [(name, NAME_PLACEHOLDER)]

    # "Jane Q Doe" is often written "Jane Doe" elsewhere in a resume.
    name_parts = name.split()

    if len(name_parts) >= 3:
        values.append(
            (f"{name_parts[0]} {name_parts[-1]}", NAME_PLACEHOLDER)
        )

    for field, placeholder in (
        ("email", "[email]"),
        ("phone", "[phone]"),
        ("linkedin_url", "[LinkedIn]"),
        ("github_url", "[GitHub]"),
        ("portfolio_url", "[website]"),
    ):
        value = profile.get(field)

        if value:
            values.append((value, placeholder))

            # Also catch the link written without https:// or www.
            bare = re.sub(r"^https?://(www\.)?", "", value)

            if bare != value:
                values.append((bare, placeholder))

    return [(value, label) for value, label in values if value]


# Placeholder -> profile field. Used to put the candidate's own saved
# details back into AI drafts AFTER the AI has answered, locally.
RESTORABLE_PLACEHOLDERS = {
    NAME_PLACEHOLDER: "name",
    "[email]": "email",
    "[phone]": "phone",
    "[LinkedIn]": "linkedin_url",
    "[GitHub]": "github_url",
    "[website]": "portfolio_url",
}


def restore_personal_details(value, profile):
    """
    Replace placeholders in an AI draft with the candidate's saved
    details. A placeholder whose value is not saved stays as it is, so
    the user can see it must be filled in - nothing is made up.
    Works on strings, lists and dicts (recursively).
    """
    if isinstance(value, str):
        for placeholder, field in RESTORABLE_PLACEHOLDERS.items():
            saved = (profile or {}).get(field)

            if saved and placeholder in value:
                value = value.replace(placeholder, saved)

        return value

    if isinstance(value, list):
        return [restore_personal_details(item, profile) for item in value]

    if isinstance(value, dict):
        return {
            key: restore_personal_details(item, profile)
            for key, item in value.items()
        }

    return value
