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
- One- and two-letter names ("C", "R", "Go") only count as an item in
  a list ("Languages: Python, Go, R"), never inside a sentence.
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
    "Machine Learning": ((), False),
    "Deep Learning": ((), False),
    "Generative AI": (("GenAI",), False),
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
    "Unit Testing": ((), False),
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


def _pattern(spelling, case_sensitive):
    # \w boundaries, but "+", "#" and "." inside names are literal, and
    # a trailing "+"/"#" must not be followed by another one (C vs C++).
    escaped = re.escape(spelling)

    return re.compile(
        r"(?<![\w+#.])" + escaped + r"(?![\w+#]|\.\w)",
        0 if case_sensitive else re.IGNORECASE,
    )


# Only detected as a list item (between commas, pipes, slashes,
# bullets, after "Languages:"/"Skills:"/"Required:"/"Preferred:"/... or
# at a line start/end).
LIST_ONLY = {"C", "R", "Go"}


def _list_item_pattern(spelling):
    separator = r"[,|/;•·\u2022]"
    return re.compile(
        r"(?:^|" + separator + r"|(?i:languages?|skills?|technologies|"
        r"tools|stack|programming|required|requirements|preferred|"
        r"qualifications|nice to have|must have|bonus)[ \t]*:)[ \t]*" + re.escape(spelling)
        + r"[ \t]*(?=" + separator + r"|$)",
        re.MULTILINE,
    )


# A name that is the start of a different, longer skill: "React" inside
# "React Native" is not React (Phase 3B).
NOT_FOLLOWED_BY = {
    "React": r"\s+Native\b",
}


def _patterns_for(name, aliases, case_sensitive):
    if name in LIST_ONLY:
        main = _list_item_pattern(name)
    elif name in NOT_FOLLOWED_BY:
        base = _pattern(name, case_sensitive)
        main = re.compile(base.pattern + "(?!" + NOT_FOLLOWED_BY[name] + ")", base.flags)
    else:
        main = _pattern(name, case_sensitive)

    patterns = [main]
    patterns += [_pattern(alias, case_sensitive) for alias in aliases]
    return patterns


_PATTERNS = [
    (name, _patterns_for(name, aliases, case_sensitive))
    for name, (aliases, case_sensitive) in SKILLS.items()
]


def detect_skills(text):
    """Catalog skills that the text supports, in catalog order."""
    text = text or ""

    return [
        name
        for name, patterns in _PATTERNS
        if any(pattern.search(text) for pattern in patterns)
    ]


def text_supports_skill(text, name):
    """True if the text mentions this skill (catalog skills only)."""
    canonical = canonical_skill(name)

    for skill, patterns in _PATTERNS:
        if skill == canonical:
            return any(pattern.search(text or "") for pattern in patterns)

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
