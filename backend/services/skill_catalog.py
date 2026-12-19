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

Phase 3C.1 additions:
- More skills (databases, data engineering, AI, security, business
  tools), each with a CATEGORY.
- skill_mentions(): every mention with its offsets, how it was written
  (the canonical name or an alias), an explicit version ("Python 3.11")
  and whether it is ambiguous: a context-only name written like the
  technology but with nothing around it to confirm it ("Go is
  important to us."). An ambiguous mention is reported, never counted.
- skill_relation(have, need): "same", "supports" (directional:
  PostgreSQL supports SQL; SQL does not prove PostgreSQL), "related"
  (similar tools, no credit) or None.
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
    "Bootstrap": ((), True),
    "Svelte": (("SvelteKit",), False),
    # Backend
    "Node.js": (("NodeJS", "Node"), True),
    "Express.js": (("ExpressJS", "Express"), False),
    "FastAPI": ((), False),
    "Flask": ((), True),
    "Django": ((), False),
    "Spring Boot": ((), False),
    "REST API": (("REST APIs", "RESTful API", "RESTful APIs", "RESTful"), False),
    "GraphQL": ((), False),
    "ASP.NET": (("ASP.NET Core", "ASP.NET MVC"), False),
    ".NET": ((".NET Core", ".NET Framework", "dotnet"), False),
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
    "Pandas": ((), False),
    "SciPy": ((), False),
    "Seaborn": ((), False),
    "NumPy": ((), False),
    "Matplotlib": ((), False),
    "Jupyter": ((), False),
    "OpenAI API": ((), False),
    "LangChain": ((), False),
    "Hugging Face": (("HuggingFace",), False),
    "Gemini": ((), True),
    "Google ADK": ((), False),
    "Vertex AI": ((), False),
    "Neural Networks": (("Neural Network", "Neural Nets"), False),
    "Embeddings": (("Vector Embeddings", "Text Embeddings"), False),
    "Vector Databases": (("Vector Database", "Vector DB", "Vector DBs", "Vector Store", "Vector Stores"), False),
    "Model Evaluation": (("Model Evaluations",), False),
    "Data Analysis": ((), False),
    "Tableau": ((), False),
    "Power BI": ((), False),
    "Excel": ((), True),
    "Spark": (("Apache Spark", "PySpark"), True),
    # Data engineering
    "Kafka": (("Apache Kafka",), True),
    "Airflow": (("Apache Airflow",), True),
    "Hadoop": (("Apache Hadoop",), False),
    "dbt": (("data build tool",), True),
    "Snowflake": ((), True),
    "Databricks": ((), False),
    "BigQuery": (("Google BigQuery",), False),
    "ETL": (("Extract, Transform, Load", "Extract-Transform-Load"), True),
    "Data Pipelines": (("Data Pipeline",), False),
    # Databases
    "MySQL": ((), False),
    "PostgreSQL": (("Postgres",), False),
    "SQLite": ((), False),
    "MongoDB": ((), False),
    "Redis": ((), False),
    "Firebase": ((), False),
    "Oracle Database": (("Oracle", "Oracle DB"), False),
    "SQL Server": (("Microsoft SQL Server", "MS SQL Server", "MSSQL"), False),
    "DynamoDB": (("Amazon DynamoDB",), False),
    "Cassandra": (("Apache Cassandra",), True),
    "NoSQL": ((), False),
    "Relational Databases": (("Relational Database", "RDBMS"), False),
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
    "Jenkins": ((), True),
    # Security
    "Network Security": ((), False),
    "Vulnerability Management": ((), False),
    "SIEM": ((), True),
    "Splunk": ((), False),
    "Wireshark": ((), False),
    "Identity and Access Management": (("Identity & Access Management", "Identity Management", "IAM"), False),
    "Incident Response": ((), False),
    # Business tools
    "Salesforce": (("Salesforce CRM", "SFDC"), False),
    "SAP": (("SAP ERP", "SAP S/4HANA", "S/4HANA"), True),
    "ServiceNow": ((), False),
    "Confluence": ((), True),
    "Microsoft 365": (("Office 365", "O365", "M365", "Microsoft Office", "MS Office"), False),
    "Google Workspace": (("G Suite", "GSuite"), False),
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
    "Communication": (("Communication Skills", "Written Communication", "Verbal Communication"), False),
    "Project Management": ((), False),
    # Phase 3G: IT support and marketing tools (career changers and
    # nontechnical candidates had postings with no recognised skills).
    "Windows": (("Microsoft Windows",), True),
    "Active Directory": ((), False),
    "CompTIA A+": ((), False),
    "Troubleshooting": ((), False),
    "HubSpot": ((), False),
    "Google Analytics": ((), False),
    "SEO": (("Search Engine Optimization",), True),
    "Canva": ((), True),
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
ALIAS_CASE_SENSITIVE = {
    "ML": True, "Golang": False, "Gen AI": False, "Retrieval-Augmented Generation": False,
    # Phase 3C.1: "Express" and "Oracle" are also an ordinary word and a
    # company; "IAM" and "SFDC" only in capitals.
    "Express": True, "Oracle": True, "IAM": True, "SFDC": True,
    # Phase 3C.1 (after the first held-out run): "shell scripting" is
    # written in lower case as often as not.
    "Shell scripting": False,
}

# Names that are also short or ordinary words: only counted in a skill
# context (see the module docstring). Keyed by the spelling, so the alias
# "Node" is context-only while "Node.js" is not.
CONTEXT_ONLY = {
    "C", "R", "Go", "Spark", "Excel", "Rust", "Node",
    # Phase 3C.1: also ordinary words or names ("bootstrap a startup",
    # "Mr. Jenkins", "Snowflake-shaped", "communication from leadership",
    # "pandas at the zoo", "worked at Oracle").
    "Bootstrap", "Jenkins", "Snowflake", "Cassandra", "Communication", "Pandas", "Express", "Oracle",
    # Phase 3G: "windows and doors", "troubleshooting a late bus".
    "Windows", "Troubleshooting",
}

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
    # A version may follow a name that ends in "+" or "#" directly ("C++17").
    word_after = r"[A-Za-z_+#&]" if spelling[-1] in "+#" else r"[\w+#&]"
    tail = r"(?!" + word_after + r"|\.\w)" + (f"(?!{not_followed_by})" if not_followed_by else "")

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
    r"(?i:\b(?:in|into|with|using|uses?|used|including|like|of|microsoft|ms|apache|advanced|proficient|"
    r"expert|intermediate|basic|strong|excellent|effective|embedded|knowledge\s+of)\s+)$"
)
_AFTER = re.compile(
    r"^\s+(?i:skills?|programming|language|developers?|development|code|scripts?|scripting|spreadsheets?|"
    r"formulas?|workbooks?|jobs?|pipelines?|clusters?|services?|apis?|backends?|experience|"
    r"data\s+warehouses?|warehouses?|databases?|db|ecosystem|framework|librar(?:y|ies)|administration|"
    r"dashboards?|reporting|queries|tooling|certification|"
    # Requirement wording right after the name: "Spark is a plus".
    r"(?:is|are|would\s+be|will\s+be)\s+(?:a\s+plus|required|preferred|a\s+must|essential|nice\s+to\s+have|"
    r"optional|helpful|a\s+bonus|mandatory)"
    # "Rust is our main language", "Postgres is our primary database".
    r"|(?:is|are)\s+(?:our|the)\s+(?:\w+\s+)?(?:language|languages|stack|framework|database|platform))\b"
)
_JOIN_BEFORE = re.compile(r"([\w.+#-]+(?:\s+[\w.+#-]+){0,2})\s*(?:,|/|&|\band\b|\bor\b)\s*$", re.IGNORECASE)
_JOIN_AFTER = re.compile(r"^\s*(?:,|/|&|\band\b|\bor\b)\s*([\w.+#-]+(?:\s+[\w.+#-]+){0,2})", re.IGNORECASE)


def _is_known(words, other_than, from_end):
    """
    True if the 1-3 words next to the name (the last words of the text
    before it, or the first words of the text after it) name another
    catalog skill that is not itself a context-only word.
    """
    parts = words.split()

    for count in range(min(3, len(parts)), 0, -1):
        chunk = " ".join(parts[-count:] if from_end else parts[:count]).rstrip(".")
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
    """[(pattern, needs_context, spelling)] for a skill and its aliases."""
    result = []

    for spelling in (name,) + tuple(aliases):
        sensitive = ALIAS_CASE_SENSITIVE.get(spelling, case_sensitive)
        result.append((
            _pattern(spelling, sensitive, NOT_FOLLOWED_BY.get(spelling, "")),
            spelling in CONTEXT_ONLY,
            spelling,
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


def _mentions(text, name, lower=None):
    lower = text.lower() if lower is None else lower

    for pattern, needs_context, spelling in _PATTERNS[name]:
        # A cheap check first: most skills are not in most texts.
        if spelling.lower() not in lower:
            continue
        for match in pattern.finditer(text):
            if not needs_context or _in_context(text, match.start(), match.end(), name):
                return True
    return False


def detect_skills(text):
    """Catalog skills that the text supports, in catalog order."""
    text = text or ""
    lower = text.lower()
    found = [name for name in SKILLS if _mentions(text, name, lower)]

    # Short names joined to another confirmed skill (see skill_mentions).
    if any(spelling.lower() in lower for spelling in CONTEXT_ONLY):
        joined = {m["skill"] for m in skill_mentions(text) if not m["ambiguous"]}
        found += [name for name in SKILLS if name in joined and name not in found]
        found = [name for name in SKILLS if name in found]
    return found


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
        {"name": name, "aliases": list(aliases), "category": CATEGORY[name]}
        for name, (aliases, _) in sorted(
            SKILLS.items(), key=lambda item: item[0].lower()
        )
    ]


# ---------------------------------------------------------------- Phase 3C.1

CATEGORIES = {
    "language": ["Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust", "Kotlin", "Swift",
                 "Ruby", "PHP", "R", "MATLAB", "Scala", "SQL", "Bash", "HTML", "CSS"],
    "frontend": ["React", "React Native", "Next.js", "Vue.js", "Angular", "Vite", "Tailwind CSS", "Redux",
                 "Bootstrap", "Svelte"],
    "backend": ["Node.js", "Express.js", "FastAPI", "Flask", "Django", "Spring Boot", "REST API", "GraphQL",
                "ASP.NET", ".NET"],
    "database": ["MySQL", "PostgreSQL", "SQLite", "MongoDB", "Redis", "Firebase", "Oracle Database", "SQL Server",
                 "DynamoDB", "Cassandra", "NoSQL", "Relational Databases"],
    "data_engineering": ["Spark", "Kafka", "Airflow", "Hadoop", "dbt", "Snowflake", "Databricks", "BigQuery", "ETL",
                         "Data Pipelines"],
    "data_science": ["Pandas", "NumPy", "SciPy", "Matplotlib", "Seaborn", "Jupyter", "Data Analysis", "Tableau",
                     "Power BI", "Excel", "Scikit-learn"],
    "ai_ml": ["Machine Learning", "Deep Learning", "Neural Networks", "Generative AI", "AI Agents", "LLMs", "RAG",
              "Prompt Engineering", "NLP", "Computer Vision", "TensorFlow", "PyTorch", "Keras", "OpenAI API",
              "LangChain", "Hugging Face", "Gemini", "Google ADK", "Vertex AI", "Embeddings", "Vector Databases",
              "Model Evaluation"],
    "cloud_devops": ["AWS", "Google Cloud", "Azure", "Docker", "Kubernetes", "Terraform", "CI/CD", "GitHub Actions",
                     "Linux", "Jenkins", "Git", "GitHub"],
    "security": ["Network Security", "Vulnerability Management", "SIEM", "Splunk", "Wireshark",
                 "Identity and Access Management", "Incident Response"],
    "business_tools": ["Jira", "Confluence", "Figma", "Salesforce", "SAP", "ServiceNow", "Microsoft 365",
                       "Google Workspace", "Postman"],
    "it_support": ["Windows", "Active Directory", "CompTIA A+", "Troubleshooting"],
    "marketing": ["HubSpot", "Google Analytics", "SEO", "Canva"],
    "practice": ["Unit Testing", "Pytest", "Jest", "Agile", "Data Structures", "Algorithms",
                 "Object-Oriented Programming", "Communication", "Project Management"],
}

CATEGORY = {name: category for category, names in CATEGORIES.items() for name in names}

# Directional: knowing the key is evidence for each value, not the other
# way round. PostgreSQL is a relational SQL database, so it supports "SQL"
# and "Relational Databases"; "SQL" alone does not prove PostgreSQL.
SUPPORTS = {
    "PostgreSQL": ("SQL", "Relational Databases"),
    "MySQL": ("SQL", "Relational Databases"),
    "SQLite": ("SQL", "Relational Databases"),
    "SQL Server": ("SQL", "Relational Databases"),
    "Oracle Database": ("SQL", "Relational Databases"),
    "MongoDB": ("NoSQL",),
    "DynamoDB": ("NoSQL",),
    "Cassandra": ("NoSQL",),
    "Redis": ("NoSQL",),
    "TypeScript": ("JavaScript",),
    "Next.js": ("React",),
    "React Native": ("React",),
    "Redux": ("React",),
    "Express.js": ("Node.js",),
    "Spring Boot": ("Java",),
    "Django": ("Python",),
    "Flask": ("Python",),
    "FastAPI": ("Python",),
    "Pandas": ("Python",),
    "NumPy": ("Python",),
    "SciPy": ("Python",),
    "Matplotlib": ("Python",),
    "Seaborn": ("Python",),
    "Scikit-learn": ("Python", "Machine Learning"),
    "PyTorch": ("Deep Learning", "Neural Networks"),
    "TensorFlow": ("Deep Learning", "Neural Networks"),
    "Keras": ("Deep Learning", "Neural Networks"),
    "Deep Learning": ("Machine Learning",),
    "Neural Networks": ("Machine Learning",),
    "NLP": ("Machine Learning",),
    "Computer Vision": ("Machine Learning",),
    "LLMs": ("Generative AI",),
    "RAG": ("LLMs",),
    "LangChain": ("LLMs",),
    "OpenAI API": ("LLMs",),
    "ASP.NET": (".NET",),
    "Tailwind CSS": ("CSS",),
    "Bootstrap": ("CSS",),
    "GitHub Actions": ("CI/CD",),
    "Jenkins": ("CI/CD",),
    "GitHub": ("Git",),
    "Airflow": ("Data Pipelines",),
    "dbt": ("SQL", "Data Pipelines"),
    "ETL": ("Data Pipelines",),
    "Splunk": ("SIEM",),
    "Wireshark": ("Network Security",),
    "Tableau": ("Data Analysis",),
    "Power BI": ("Data Analysis",),
}

# Symmetric: similar tools. Related is a hint, never credit for the other.
RELATED = [
    {"AWS", "Azure", "Google Cloud"},
    {"React", "Vue.js", "Angular", "Svelte"},
    {"Docker", "Kubernetes"},
    {"TensorFlow", "PyTorch", "Keras"},
    {"PostgreSQL", "MySQL", "SQLite", "SQL Server", "Oracle Database"},
    {"MongoDB", "DynamoDB", "Cassandra", "Firebase"},
    {"Tableau", "Power BI"},
    {"Jira", "Confluence"},
    {"Java", "Kotlin", "Scala"},
    {"C", "C++"},
    {"Flask", "Django", "FastAPI"},
    {"Snowflake", "BigQuery", "Databricks"},
    {"Spark", "Hadoop", "Databricks"},
    {"Jenkins", "GitHub Actions"},
    {"Microsoft 365", "Google Workspace"},
    {"Salesforce", "ServiceNow"},
    {"LLMs", "NLP"},
    {"Embeddings", "Vector Databases", "RAG"},
]


def _supported_by(name):
    """Everything the skill supports, following the arrows (PostgreSQL -> SQL)."""
    seen, todo = set(), list(SUPPORTS.get(name, ()))

    while todo:
        other = todo.pop()
        if other not in seen:
            seen.add(other)
            todo.extend(SUPPORTS.get(other, ()))
    return seen


def skill_relation(have, need):
    """
    How a skill someone has relates to one a posting names:
    "same", "supports" (have is evidence for need), "related" (similar,
    no credit) or None. Directional: skill_relation("PostgreSQL", "SQL")
    is "supports"; skill_relation("SQL", "PostgreSQL") is "related" at
    most, never "supports".
    """
    have, need = canonical_skill(have), canonical_skill(need)

    if skill_key(have) == skill_key(need):
        return "same"
    if need in _supported_by(have):
        return "supports"
    if any(have in family and need in family for family in RELATED) or have in _supported_by(need):
        return "related"
    return None


# "HTML5" is HTML version 5.
_VERSION_IN_SPELLING = {"HTML5": "5", "CSS3": "3"}
_VERSION = re.compile(
    r"\s?v?(\d{1,4}(?:\.\d{1,3}){0,2})(?!\d|,\d)(?!\s*(?:\+|[-–]\s*\d|years?\b|yrs?\b|months?\b|%|k\b))"
)


def _version(text, spelling, end):
    if spelling in _VERSION_IN_SPELLING:
        return _VERSION_IN_SPELLING[spelling]
    found = _VERSION.match(text, end)
    return found.group(1) if found else None


def skill_mentions(text):
    """
    Every catalog skill the text names, in reading order:
    [{"skill", "start", "end", "text", "match", "version", "ambiguous",
    "category"}].

    - match: "exact" (the canonical name) or "alias".
    - version: the version written with it ("Java 17" -> "17"), or None.
    - ambiguous: a context-only name ("Go", "Spark", "Jenkins") written as
      the technology is written but with nothing around it to confirm it.
      Reported so it is not silently lost, never counted as a skill.
    - A name inside a longer one (C in C++, GitHub in GitHub Actions) is
      not reported (longest match).
    """
    text = text or ""
    lower = text.lower()
    found = []

    for name in SKILLS:
        for pattern, needs_context, spelling in _PATTERNS[name]:
            if spelling.lower() not in lower:
                continue
            for match in pattern.finditer(text):
                start, end = match.start(), match.end()
                ambiguous = False
                if needs_context and not _in_context(text, start, end, name):
                    # Only a name written exactly like the technology is
                    # worth reporting; "go" or "spark" in lower case is a
                    # word.
                    if match.group(0) != spelling:
                        continue
                    ambiguous = True
                found.append({
                    "skill": name, "start": start, "end": end, "text": match.group(0),
                    "match": "exact" if spelling == name else "alias",
                    "version": _version(text, spelling, end),
                    "ambiguous": ambiguous, "category": CATEGORY[name],
                })

    # Longest match: drop a mention inside a longer one ("Oracle" inside
    # "Oracle DB", "SQL Server" inside "Microsoft SQL Server").
    found.sort(key=lambda m: (m["start"], -(m["end"] - m["start"])))
    result = []
    for mention in found:
        if any(other["start"] <= mention["start"] and mention["end"] <= other["end"] for other in result):
            continue
        result.append(mention)

    # A short name joined to a confirmed skill on the same line counts too:
    # "experience in Go or Rust" (Go has its context, Rust is joined to it).
    changed = True
    while changed:
        changed = False
        for index, mention in enumerate(result):
            if not mention["ambiguous"]:
                continue
            for other in result[max(0, index - 1):index] + result[index + 1:index + 2]:
                if other["ambiguous"]:
                    continue
                left, right = (other, mention) if other["start"] < mention["start"] else (mention, other)
                between = text[left["end"]:right["start"]]
                if "\n" not in between and re.fullmatch(r"\s*(?:,|/|&|and|or|,\s*and|,\s*or)\s*", between, re.IGNORECASE):
                    mention["ambiguous"] = False
                    changed = True
    return result
