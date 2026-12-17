"""
Known technical skills: detection in resume text, canonical names and
searchable suggestions.

Detection rules (to avoid false matches):
- Whole words only: "rag" does not match "storage", "git" does not
  match "digital", "java" does not match "javascript".
- Words that are also ordinary English words ("React", "Rust",
  "Swift", "Git", "RAG", "Pandas") must be written the way the
  technology is written (case-sensitive), so "react to feedback" is
  not a skill.
- Names that are also short or ordinary words ("C", "R", "Go", "Spark",
  "Excel", "Rust", "Node") only count in a skill context (Phase 3C): an
  item in a list or bullet, a labelled line ("Skills:", "Required:"),
  after "with", "in", "using", "Microsoft", "Apache"..., before
  "programming", "skills", "spreadsheets"..., or joined to another known
  skill by "and", "or", "/" or a comma. So "Experience with Go" and
  "Python or R" count; "Go to the office", "R&D", "Spark curiosity",
  "Excel at teamwork", "Rust Belt" and "Node in a linked list" do not.
- A skill is only reported if the resume text supports it. Nothing is
  guessed from job titles, schools or other details.
"""

import re


# name -> (aliases, case_sensitive)
# Aliases are other spellings that mean the same skill.
SKILLS = {
    # Languages
    "Python": ((), False),
    "Java": ((), False),
    "JavaScript": (("JS",), False),
    "TypeScript": ((), False),
    "C": ((), True),
    "C++": (("CPP",), False),
    "C#": (("C Sharp",), False),
    "Go": (("Golang",), True),
    "Rust": ((), True),
    "Kotlin": ((), False),
    "Swift": ((), True),
    "Ruby": ((), True),
    "PHP": ((), False),
    "R": ((), True),
    "MATLAB": ((), False),
    "Scala": ((), True),
    "SQL": ((), False),
    "Bash": (("Shell scripting",), True),
    "HTML": (("HTML5",), False),
    "CSS": (("CSS3",), False),
    # Frontend
    "React": (("React.js", "ReactJS"), True),
    "React Native": ((), False),
    "Next.js": (("NextJS",), False),
    "Vue.js": (("Vue", "VueJS"), True),
    "Angular": ((), True),
    "Vite": ((), True),
    "Tailwind CSS": (("Tailwind",), False),
    "Redux": ((), True),
    # Backend
    "Node.js": (("NodeJS", "Node"), True),
    "Express.js": (("ExpressJS",), False),
    "FastAPI": ((), False),
    "Flask": ((), True),
    "Django": ((), False),
    "Spring Boot": ((), False),
    "REST API": (("REST APIs", "RESTful API", "RESTful APIs", "RESTful"), False),
    "GraphQL": ((), False),
    # Data / ML / AI
    "Machine Learning": (("ML",), False),
    "Deep Learning": ((), False),
    "Generative AI": (("GenAI", "Gen AI"), False),
    "AI Agents": (("AI Agent",), False),
    "LLMs": (("LLM", "Large Language Models"), False),
    "RAG": (("Retrieval-Augmented Generation",), True),
    "Prompt Engineering": ((), False),
    "NLP": (("Natural Language Processing",), False),
    "Computer Vision": ((), False),
    "TensorFlow": ((), False),
    "PyTorch": ((), False),
    "Keras": ((), False),
    "Scikit-learn": (("sklearn", "scikit learn"), False),
    "Pandas": ((), True),
    "NumPy": ((), False),
    "Matplotlib": ((), False),
    "Jupyter": ((), False),
    "OpenAI API": ((), False),
    "LangChain": ((), False),
    "Hugging Face": (("HuggingFace",), False),
    "Gemini": ((), True),
    "Google ADK": ((), False),
    "Vertex AI": ((), False),
    "Data Analysis": ((), False),
    "Tableau": ((), False),
    "Power BI": ((), False),
    "Excel": ((), True),
    "Spark": (("Apache Spark", "PySpark"), True),
    # Databases
    "MySQL": ((), False),
    "PostgreSQL": (("Postgres",), False),
    "SQLite": ((), False),
    "MongoDB": ((), False),
    "Redis": ((), False),
    "Firebase": ((), False),
    # Cloud / DevOps
    "AWS": (("Amazon Web Services",), False),
    "Google Cloud": (("GCP", "Google Cloud Platform"), False),
    "Azure": ((), True),
    "Docker": ((), False),
    "Kubernetes": (("K8s",), False),
    "Terraform": ((), False),
    "CI/CD": ((), False),
    "GitHub Actions": ((), False),
    "Linux": ((), False),
    # Tools / practice
    "Git": ((), True),
    "GitHub": ((), False),
    "Jira": ((), True),
    "Figma": ((), False),
    "Postman": ((), True),
    "Unit Testing": (("Unit tests",), False),
    "Pytest": ((), False),
    "Jest": ((), True),
    "Agile": (("Scrum",), True),
    "Data Structures": ((), False),
    "Algorithms": ((), False),
    "Object-Oriented Programming": (("OOP",), False),
}


def skill_key(name):
    """Comparison key: case, spaces and dots do not matter."""
    return re.sub(r"[\s.]+", " ", (name or "").strip().lower())


# Lower-case alias/name -> canonical name.
_CANONICAL = {}

for _name, (_aliases, _) in SKILLS.items():
    for _spelling in (_name,) + tuple(_aliases):
        _CANONICAL[skill_key(_spelling)] = _name


def canonical_skill(name):
    """
    The catalog spelling of a skill ("postgres" -> "PostgreSQL"), or
    the user's own text (trimmed, inner spaces collapsed) if unknown.
    """
    text = re.sub(r"\s+", " ", (name or "").strip())

    return _CANONICAL.get(skill_key(text), text)


# Aliases whose case rule differs from their skill's (Phase 3C).
# "ML" only in capitals ("5 ml" is not Machine Learning); "golang",
# "gen AI" and "retrieval-augmented generation" in any case.
ALIAS_CASE_SENSITIVE = {"ML": True, "Golang": False, "Gen AI": False, "Retrieval-Augmented Generation": False}

# Names that are also short or ordinary words: only counted in a skill
# context (see the module docstring). Keyed by the spelling, so the alias
# "Node" is context-only while "Node.js" is not.
CONTEXT_ONLY = {"C", "R", "Go", "Spark", "Excel", "Rust", "Node"}

# A name that is the start of a different, longer skill: "React" inside
# "React Native" is not React (Phase 3B).
NOT_FOLLOWED_BY = {
    "React": r"\s+Native\b",
}


def _pattern(spelling, case_sensitive, not_followed_by=""):
    # \w boundaries, but "+", "#" and "." inside names are literal, and
    # a trailing "+"/"#" must not be followed by another one (C vs C++).
    # "&" after a name is not a boundary either ("R&D").
    escaped = re.escape(spelling)
    tail = r"(?![\w+#&]|\.\w)" + (f"(?!{not_followed_by})" if not_followed_by else "")

    return re.compile(
        r"(?<![\w+#.&])" + escaped + tail,
        0 if case_sensitive else re.IGNORECASE,
    )


_SEPARATOR = r"[,|/;•·\u2022]"
_BULLET = r"(?:[-*•·\u2022]|\d{1,2}[.)])"

# A line label that makes everything after it a list of skills.
_LABEL = (
    r"(?i:(?:technical\s+)?skills?|languages?|technologies|tools|tech\s+stack|stack|programming|"
    r"required|requirements|preferred|qualifications|nice[- ]to[- ]haves?|must[- ]haves?|bonus(?:\s+points)?|"
    r"tags|keywords)"
)

_BEFORE = re.compile(
    r"(?i:\b(?:in|with|using|uses?|used|including|like|of|microsoft|ms|apache|advanced|proficient|"
    r"expert|intermediate|basic|strong|knowledge\s+of)\s+)$"
)
_AFTER = re.compile(
    r"^\s+(?i:skills?|programming|language|developers?|development|code|scripts?|scripting|spreadsheets?|"
    r"formulas?|workbooks?|jobs?|pipelines?|clusters?|services?|apis?|backends?|experience)\b"
)
_JOIN_BEFORE = re.compile(r"([\w.+#]+(?:\s+[\w.+#]+){0,2})\s*(?:,|/|&|\band\b|\bor\b)\s*$", re.IGNORECASE)
_JOIN_AFTER = re.compile(r"^\s*(?:,|/|&|\band\b|\bor\b)\s*([\w.+#]+(?:\s+[\w.+#]+){0,2})", re.IGNORECASE)


def _is_known(words, other_than, from_end):
    """
    True if the 1-3 words next to the name (the last words of the text
    before it, or the first words of the text after it) name another
    catalog skill that is not itself a context-only word.
    """
    parts = words.split()

    for count in range(min(3, len(parts)), 0, -1):
        chunk = " ".join(parts[-count:] if from_end else parts[:count])
        name = _CANONICAL.get(skill_key(chunk))

        if name and name != other_than and chunk not in CONTEXT_ONLY:
            return True
    return False


def _in_context(text, start, end, name):
    """A skill context around text[start:end] (one line)."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end == -1 else line_end
    before, after = text[line_start:start], text[end:line_end]

    # A list or bullet item: the name is the whole item.
    if re.search(r"(?:^\s*" + _BULLET + r"?|" + _SEPARATOR + r")\s*$", before) and re.match(
        r"\s*(?:" + _SEPARATOR + r"|[.;]?\s*$)", after
    ):
        return True
    # A labelled line: "Skills: ...", "Required: ...", "Must-haves: ...".
    if re.match(r"^\s*" + _BULLET + r"?\s*" + _LABEL + r"[^:\n]{0,25}:", before):
        return True
    if _BEFORE.search(before) or _AFTER.match(after):
        return True
    # Joined to another known skill: "Python or R", "Go and Python".
    joined_before = _JOIN_BEFORE.search(before)
    joined_after = _JOIN_AFTER.match(after)
    return bool(
        (joined_before and _is_known(joined_before.group(1), name, from_end=True))
        or (joined_after and _is_known(joined_after.group(1), name, from_end=False))
    )


def _spellings(name, aliases, case_sensitive):
    """[(pattern, needs_context)] for a skill and its aliases."""
    result = []

    for spelling in (name,) + tuple(aliases):
        sensitive = ALIAS_CASE_SENSITIVE.get(spelling, case_sensitive)
        result.append((
            _pattern(spelling, sensitive, NOT_FOLLOWED_BY.get(spelling, "")),
            spelling in CONTEXT_ONLY,
        ))

    return result


def _longer_names():
    """
    Longest match (Phase 3C): a spelling that is the start of another
    skill's spelling ("GitHub" in "GitHub Actions", "React" in "React
    Native") does not count when the rest of the longer name follows.
    """
    spellings = [(name, spelling) for name, (aliases, _) in SKILLS.items() for spelling in (name,) + tuple(aliases)]

    for name, short in spellings:
        rests = sorted({
            long[len(short):].strip()
            for other, long in spellings
            if other != name and long.lower().startswith(short.lower() + " ")
        })
        if rests:
            parts = [NOT_FOLLOWED_BY[short]] if short in NOT_FOLLOWED_BY else []
            for rest in rests:
                part = r"\s+" + re.escape(rest) + r"\b"
                if part not in parts:
                    parts.append(part)
            NOT_FOLLOWED_BY[short] = "|".join(parts)


_longer_names()

_PATTERNS = {
    name: _spellings(name, aliases, case_sensitive)
    for name, (aliases, case_sensitive) in SKILLS.items()
}


def _mentions(text, name):
    for pattern, needs_context in _PATTERNS[name]:
        for match in pattern.finditer(text):
            if not needs_context or _in_context(text, match.start(), match.end(), name):
                return True
    return False


def detect_skills(text):
    """Catalog skills that the text supports, in catalog order."""
    text = text or ""

    return [name for name in SKILLS if _mentions(text, name)]


def text_supports_skill(text, name):
    """True if the text mentions this skill (catalog skills only)."""
    canonical = canonical_skill(name)

    if canonical in _PATTERNS:
        return _mentions(text or "", canonical)

    # Not in the catalog: a whole-word, case-insensitive mention.
    return bool(_pattern(canonical, False).search(text or ""))


def dedupe_skills(names):
    """Canonical names, first spelling kept, duplicates removed."""
    seen = set()
    result = []

    for name in names or []:
        canonical = canonical_skill(name)
        key = skill_key(canonical)

        if canonical and key not in seen:
            seen.add(key)
            result.append(canonical)

    return result


def catalog():
    """For the frontend's searchable suggestions."""
    return [
        {"name": name, "aliases": list(aliases)}
        for name, (aliases, _) in sorted(
            SKILLS.items(), key=lambda item: item[0].lower()
        )
    ]
