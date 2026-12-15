import re


EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
)

PHONE_PATTERN = re.compile(
    r"(\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}"
)

LINKEDIN_PATTERN = re.compile(
    r"(https?://)?(www\.)?linkedin\.com/in/[A-Za-z0-9\-_/]+",
    re.IGNORECASE,
)

# A GitHub PROFILE link (github.com/username), not a repository link
# (github.com/username/project).
GITHUB_PROFILE_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/"
    r"([A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})"
    r"(?=/?(?:$|[\s|,;)\]•]))",
    re.IGNORECASE,
)

# Any GitHub link (profile or repository) - used for privacy redaction.
GITHUB_ANY_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9\-]+",
    re.IGNORECASE,
)

# username.github.io with no further path = a personal site.
GITHUB_PAGES_ROOT_PATTERN = re.compile(
    r"(?:https?://)?\b[A-Za-z0-9-]+\.github\.io/?(?=$|[\s|,;)\]•])",
    re.IGNORECASE,
)

# "Portfolio: janedoe.dev", "Website - https://...", ...
PORTFOLIO_LABEL_PATTERN = re.compile(
    r"\b(?:portfolio|website|personal\s+website|personal\s+site)"
    r"\s*[:\-–|]\s*(\S+)",
    re.IGNORECASE,
)

URL_TOKEN_PATTERN = re.compile(
    r"^(?P<scheme>https?://)?(?P<www>www\.)?"
    r"(?P<host>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?P<tld>[A-Za-z]{2,}))"
    r"(?P<path>/\S*)?$"
)

# Without http:// or www., only accept these endings, so that words
# like "Node.js" or "React.js" are never mistaken for a website.
SCHEMELESS_TLDS = {
    "com", "dev", "me", "io", "net", "org", "app", "site", "tech",
    "xyz", "page", "co", "ai", "info", "online", "design", "codes",
}

NOT_PORTFOLIO_HOSTS = ("linkedin.com", "github.com")

HEADER_LINE_COUNT = 5


def extract_email(resume_text: str):
    match = EMAIL_PATTERN.search(resume_text or "")
    return match.group(0) if match else None


def extract_phone(resume_text: str):
    match = PHONE_PATTERN.search(resume_text or "")
    return match.group(0).strip() if match else None


def extract_linkedin_url(resume_text: str):
    match = LINKEDIN_PATTERN.search(resume_text or "")

    if not match:
        return None

    url = match.group(0)

    if not url.lower().startswith("http"):
        url = f"https://{url}"

    return url


def extract_github_url(resume_text: str):
    """github.com/username only - a repository link is not a profile."""
    match = GITHUB_PROFILE_PATTERN.search(resume_text or "")

    if not match:
        return None

    return f"https://github.com/{match.group(1)}"


def _as_website_url(token):
    """Return token as an https URL if it looks like a website, else None."""
    token = (token or "").strip().rstrip(".,;:)]")

    if not token or "@" in token:
        return None

    match = URL_TOKEN_PATTERN.match(token)

    if not match:
        return None

    host = match.group("host").lower()

    if any(
        host == blocked or host.endswith("." + blocked)
        for blocked in NOT_PORTFOLIO_HOSTS
    ):
        return None

    has_prefix = match.group("scheme") or match.group("www")

    if not has_prefix and match.group("tld").lower() not in SCHEMELESS_TLDS:
        return None

    if not match.group("scheme"):
        token = f"https://{token}"

    return token


def extract_portfolio_url(resume_text: str):
    """
    A personal website, only when the resume makes that clear:
    1. a labeled link ("Portfolio: ...", "Website: ..."), or
    2. a website link on a contact line near the top of the resume
       (the line with the email / phone / LinkedIn / GitHub), or
    3. a username.github.io site.
    Otherwise None - a project or company link is never guessed to be
    the candidate's portfolio.
    """
    text = resume_text or ""

    for match in PORTFOLIO_LABEL_PATTERN.finditer(text):
        url = _as_website_url(match.group(1))

        if url:
            return url

    header_lines = [
        line for line in text.splitlines() if line.strip()
    ][:HEADER_LINE_COUNT]

    for line in header_lines:
        # Only the contact line(s): a summary line such as "Built apps
        # with socket.io" must not turn socket.io into a portfolio.
        is_contact_line = (
            EMAIL_PATTERN.search(line)
            or PHONE_PATTERN.search(line)
            or LINKEDIN_PATTERN.search(line)
            or GITHUB_ANY_PATTERN.search(line)
        )

        if not is_contact_line:
            continue

        line = EMAIL_PATTERN.sub(" ", line)

        for token in re.split(r"[\s|,;•]+", line):
            url = _as_website_url(token)

            if url:
                return url

    match = GITHUB_PAGES_ROOT_PATTERN.search(text)

    if match:
        url = match.group(0).rstrip("/")

        if not url.lower().startswith("http"):
            url = f"https://{url}"

        return url

    return None


def extract_contact_info(resume_text: str):
    return {
        "email": extract_email(resume_text),
        "phone": extract_phone(resume_text),
        "linkedin_url": extract_linkedin_url(resume_text),
        "github_url": extract_github_url(resume_text),
        "portfolio_url": extract_portfolio_url(resume_text),
    }
