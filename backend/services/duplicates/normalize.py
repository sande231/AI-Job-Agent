"""
Phase 4B: local normalization of source postings for duplicate detection.

Everything here works on the posting alone: no network, no AI, no
candidate data. The original values are never changed; these functions
return separate comparison forms. See
evaluation/ground_truth/phase4b_decision_policy.md, section 2.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit

NORMALIZATION_VERSION = "4b.1"

# ---------------------------------------------------------------------------
# Text basics
# ---------------------------------------------------------------------------

_NON_WORD = re.compile(r"[^0-9a-z]+")


def fold(text):
    """NFKC, accents removed, case-folded (comparison only)."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return text.casefold()


def words(text):
    return [w for w in _NON_WORD.split(fold(text).replace("&", " and ").replace("'", "").replace("\u2019", ""))
            if w]


def ascii_lower(text):
    """SQLite's LOWER(x): ASCII letters lowered only."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in str(text or ""))


def ascii_lower_trim(text):
    """SQLite's LOWER(TRIM(x)): spaces trimmed, ASCII letters lowered only."""
    return ascii_lower(str(text or "").strip(" "))


def legacy_identity_key(title, company, location):
    """The key of the lookup used before Phase 4B (same title, company and
    location under SQLite's LOWER(TRIM())), now stored and indexed."""
    return "\x1f".join(ascii_lower_trim(v) for v in (title, company, location or ""))


def legacy_url_key(url):
    """
    The key of the link lookup used before Phase 4B: a saved link matched
    when LOWER(link) equalled LOWER(base) or started with LOWER(base) + "?",
    base being the incoming link without query, fragment and trailing "/".
    For a saved link that is its ASCII-lowered text up to the first "?".
    """
    text = ascii_lower(url) if url else ""
    return text.split("?", 1)[0] if text else None


def legacy_url_base(url):
    """The incoming side of the pre-4B link lookup (None for no link)."""
    base = (url or "").split("?")[0].split("#")[0].rstrip("/")
    return ascii_lower(base) or None


# ---------------------------------------------------------------------------
# Employers
# ---------------------------------------------------------------------------

LEGAL_SUFFIXES = {"inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co", "company", "plc",
                  "lp", "llp", "pllc", "gmbh", "group"}
AGENCY_WORDS = {"staffing", "recruiting", "recruitment", "recruiters", "talent", "personnel", "workforce"}

# Documented aliases: employer key -> the key it is the same employer as.
# Empty by default. Adding an entry is the project owner's decision (two
# names are only merged when someone has checked they are one employer).
COMPANY_ALIASES = {}


def employer_key(name):
    tokens = words(name)
    if len(tokens) > 1 and tokens[0] == "the":
        tokens = tokens[1:]
    # "L.L.C." becomes l l c.
    while len(tokens) > 3 and tokens[-3:] == ["l", "l", "c"]:
        tokens = tokens[:-3]
    while len(tokens) > 1 and tokens[-1] in LEGAL_SUFFIXES:
        tokens = tokens[:-1]
    key = " ".join(tokens)
    return COMPANY_ALIASES.get(key, key)


def _initials(key):
    return "".join(t[0] for t in key.split() if t not in ("and", "of", "the"))


def employer_relation(a, b):
    """same / initials / agency / different / unknown (policy section 2)."""
    if not a or not b:
        return "unknown"
    if a == b:
        return "same"
    if any(w in AGENCY_WORDS for w in a.split()) != any(w in AGENCY_WORDS for w in b.split()):
        return "agency"
    for short, long in ((a, b), (b, a)):
        if " " not in short and len(short) >= 2 and len(long.split()) >= 2 and _initials(long) == short:
            return "initials"
    return "different"


# ---------------------------------------------------------------------------
# Titles
# ---------------------------------------------------------------------------

ABBREVIATIONS = {
    "sr": ["senior"], "snr": ["senior"], "jr": ["junior"], "eng": ["engineer"], "engr": ["engineer"],
    "engineering": ["engineer"], "mgr": ["manager"], "admin": ["administrative"], "asst": ["assistant"],
    "coord": ["coordinator"], "rep": ["representative"], "spec": ["specialist"], "tech": ["technician"],
    "dev": ["developer"], "swe": ["software", "engineer"], "internship": ["intern"], "interns": ["intern"],
    "ops": ["operations"], "and": ["and"],
}
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}
LEVELS = {"intern", "junior", "senior", "staff", "principal", "lead", "manager", "director", "newgrad"}
SEASONS = {"spring": "spring", "summer": "summer", "fall": "fall", "autumn": "fall", "winter": "winter"}
EMPLOYMENT_WORDS = {"temporary": "temporary", "temp": "temporary", "contract": "contract", "contractor": "contract",
                    "seasonal": "seasonal", "coop": "coop"}
ARRANGEMENT_WORDS = {"remote", "hybrid", "onsite", "wfh"}
FILLER = {"the", "a", "an", "job", "position", "opening", "role", "new", "now", "hiring", "urgent", "immediate",
          "start", "only"}
_SEPARATORS = re.compile(r"\s+[-\u2013\u2014|/:]\s+|\s*[,(){}\[\]]\s*|\s+for\s+|\s+on the\s+")


@dataclass(frozen=True)
class TitleFacts:
    core: str                       # the job title without its distinguishing features
    core_tokens: frozenset
    levels: frozenset
    level_numbers: frozenset
    seasons: frozenset
    years: frozenset
    employment: frozenset
    specialization: frozenset
    arrangement: frozenset

    def features(self):
        return (self.levels, self.level_numbers, self.seasons, self.years, self.employment, self.specialization)


def _title_tokens(segment):
    text = fold(segment).replace("&", " and ")
    text = re.sub(r"\bco[\s-]?op\b", " coop ", text)
    text = re.sub(r"\bpart[\s-]?time\b", " parttime ", text)
    text = re.sub(r"\bfull[\s-]?time\b", " fulltime ", text)
    text = re.sub(r"\bon[\s-]?site\b|\bin[\s-]office\b", " onsite ", text)
    text = re.sub(r"\bnew[\s-]grad(uate)?s?\b|\buniversity grad(uate)?s?\b|\bclass of\b", " newgrad ", text)
    out = []
    for token in _NON_WORD.split(text):
        if not token:
            continue
        out.extend(ABBREVIATIONS.get(token, [token]))
    return out


def title_facts(title):
    raw = str(title or "")
    segments = [s for s in _SEPARATORS.split(" " + raw + " ") if s and s.strip()]
    levels, numbers, seasons, years, employment, spec, arrangement = set(), set(), set(), set(), set(), set(), set()
    core = []
    for index, segment in enumerate(segments):
        for token in _title_tokens(segment):
            if token in LEVELS:
                levels.add(token)
            elif token in ROMAN and index == 0 and core:
                numbers.add(ROMAN[token])
            elif token.isdigit() and len(token) == 4 and 2000 <= int(token) <= 2099:
                years.add(token)
            elif token.isdigit() and len(token) == 1 and core:
                numbers.add(token)
            elif token in SEASONS:
                seasons.add(SEASONS[token])
            elif token in ("parttime", "fulltime"):
                employment.add(token)
            elif token in EMPLOYMENT_WORDS:
                employment.add(EMPLOYMENT_WORDS[token])
            elif token in ARRANGEMENT_WORDS:
                arrangement.add("onsite" if token == "onsite" else token)
            elif token in FILLER or token in ("of", "and", "in", "at", "to"):
                if index == 0 and token in ("of", "and") and core:
                    core.append(token)
            elif index == 0:
                core.append(token)
            else:
                spec.add(token)
    return TitleFacts(core=" ".join(core), core_tokens=frozenset(core), levels=frozenset(levels),
                      level_numbers=frozenset(numbers), seasons=frozenset(seasons), years=frozenset(years),
                      employment=frozenset(employment), specialization=frozenset(spec),
                      arrangement=frozenset(arrangement))


ONE_SIDED_LEVELS = {"junior", "senior", "staff", "principal", "lead", "manager", "director", "intern", "newgrad"}


def title_contradiction(a, b):
    """A distinguishing feature that makes two titles different openings, or None."""
    if a.levels != b.levels:
        if (a.levels ^ b.levels) & ONE_SIDED_LEVELS:
            return "different seniority or level"
    if a.level_numbers and b.level_numbers and a.level_numbers != b.level_numbers:
        return "different level numbers"
    if a.seasons and b.seasons and a.seasons != b.seasons:
        return "different seasons"
    if a.years and b.years and a.years != b.years:
        return "different years or graduation cohorts"
    if a.employment and b.employment and a.employment != b.employment:
        return "different employment types"
    if a.specialization and b.specialization and not (a.specialization & b.specialization):
        return "different teams or specialties"
    return None


def token_jaccard(a, b):
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

STATE_CODES = {
    "alabama": "al", "alaska": "ak", "arizona": "az", "arkansas": "ar", "california": "ca", "colorado": "co",
    "connecticut": "ct", "delaware": "de", "district of columbia": "dc", "florida": "fl", "georgia": "ga",
    "hawaii": "hi", "idaho": "id", "illinois": "il", "indiana": "in", "iowa": "ia", "kansas": "ks",
    "kentucky": "ky", "louisiana": "la", "maine": "me", "maryland": "md", "massachusetts": "ma", "michigan": "mi",
    "minnesota": "mn", "mississippi": "ms", "missouri": "mo", "montana": "mt", "nebraska": "ne", "nevada": "nv",
    "new hampshire": "nh", "new jersey": "nj", "new mexico": "nm", "new york": "ny", "north carolina": "nc",
    "north dakota": "nd", "ohio": "oh", "oklahoma": "ok", "oregon": "or", "pennsylvania": "pa",
    "rhode island": "ri", "south carolina": "sc", "south dakota": "sd", "tennessee": "tn", "texas": "tx",
    "utah": "ut", "vermont": "vt", "virginia": "va", "washington": "wa", "west virginia": "wv",
    "wisconsin": "wi", "wyoming": "wy",
}
CODES = set(STATE_CODES.values())
COUNTRIES = {"us": "us", "usa": "us", "united states": "us", "united states of america": "us", "u s": "us",
             "canada": "ca-country", "uk": "gb", "united kingdom": "gb", "mexico": "mx", "europe": "europe",
             "emea": "emea", "anywhere": None, "worldwide": None, "global": None}


@dataclass(frozen=True)
class LocationFacts:
    cities: frozenset = field(default_factory=frozenset)   # {(city, state)}
    arrangement: str = None                                  # remote / hybrid / onsite / None
    region: str = None                                       # remote restriction (a country or region)
    country: str = None
    multiple: bool = False
    unknown: bool = True


def _place(part):
    """(city, state, country) from 'City, ST', 'City, State', 'City, State, Country'."""
    pieces = [p.strip() for p in part.split(",") if p.strip()]
    country = None
    if pieces and pieces[-1] in COUNTRIES:
        country = COUNTRIES[pieces[-1]]
        pieces = pieces[:-1]
    if len(pieces) >= 2:
        state = pieces[-1]
        code = state if state in CODES else STATE_CODES.get(state)
        if code:
            return (pieces[0], code), country or "us"
        return (pieces[0], state), country
    if len(pieces) == 1:
        piece = pieces[0]
        if piece in STATE_CODES or piece in CODES:
            return None, country or "us"
        if piece in COUNTRIES:
            return None, COUNTRIES[piece]
        return (piece, None), country
    return None, country


def location_facts(text, title=None):
    raw = fold(text).strip()
    arrangement = None
    title_arrangement = title.arrangement if title is not None else frozenset()
    if not raw:
        if title_arrangement:
            return LocationFacts(arrangement=sorted(title_arrangement)[0], unknown=False)
        return LocationFacts()
    if re.search(r"\bhybrid\b", raw):
        arrangement = "hybrid"
    elif re.search(r"\bremote\b|\bwork from home\b|\banywhere\b", raw):
        arrangement = "remote"
    elif re.search(r"\bon[\s-]?site\b|\bin[\s-]office\b", raw):
        arrangement = "onsite"
    if arrangement is None and title_arrangement:
        arrangement = sorted(title_arrangement)[0]
    multiple = bool(re.search(r"multiple locations|various locations|several locations", raw))
    cleaned = re.sub(r"\b(hybrid|remote|on[\s-]?site|in[\s-]office|work from home|only|based)\b", " ", raw)
    cleaned = re.sub(r"[()\[\]]", " ", cleaned)
    cleaned = re.sub(r"\s+-\s+|^\s*-\s*|\s*-\s*$", " ; ", cleaned)
    parts = [p.strip(" ,") for p in re.split(r";|\s/\s|\|| and (?!vision)", cleaned)]
    cities, countries = set(), set()
    region = None
    for part in parts:
        part = re.sub(r"\s+", " ", part).strip(" ,")
        if not part:
            continue
        if part in COUNTRIES:
            countries.add(COUNTRIES[part])
            if arrangement == "remote":
                region = COUNTRIES[part]
            continue
        city, country = _place(part)
        if city:
            cities.add(city)
        if country:
            countries.add(country)
    if arrangement == "remote" and region is None and len(countries) == 1 and not cities:
        region = next(iter(countries))
    return LocationFacts(cities=frozenset(cities), arrangement=arrangement, region=region,
                         country=next(iter(countries)) if len(countries) == 1 else None,
                         multiple=multiple or len(cities) > 1, unknown=False)


def location_relation(a, b):
    """
    compatible / unknown / different_cities / arrangement_differs /
    region_conflict (policy sections 3 and 4).
    """
    if a.unknown or b.unknown or a.multiple and not a.cities or b.multiple and not b.cities:
        return "unknown"
    remote_a = a.arrangement == "remote" and not a.cities
    remote_b = b.arrangement == "remote" and not b.cities
    if remote_a and remote_b:
        if a.region and b.region and a.region != b.region:
            return "region_conflict"
        return "compatible"
    if remote_a != remote_b:
        return "arrangement_differs"
    if a.cities and b.cities:
        names_a = {city for city, _ in a.cities}
        names_b = {city for city, _ in b.cities}
        if a.cities & b.cities or a.cities <= b.cities or b.cities <= a.cities:
            pass
        elif not (names_a & names_b):
            return "different_cities"
        if a.arrangement and b.arrangement and a.arrangement != b.arrangement:
            return "arrangement_differs"
        return "compatible"
    return "unknown"


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------

TRACKING = {"gclid", "dclid", "fbclid", "msclkid", "mc_cid", "mc_eid", "_hsenc", "_hsmi", "igshid", "yclid", "ref",
            "referrer", "trk"}
PROVIDER_TRACKING = {"adzuna.": {"se", "v"}}  # Adzuna's own redirect links
JOB_ID_PARAMS = {"gh_jid", "jobid", "job_id", "jid", "jk", "vjk", "reqid", "req_id", "requisitionid",
                 "requisition_id", "postingid", "posting_id", "id", "openingid", "opening_id", "job"}
GENERIC_SEGMENTS = {"careers", "career", "jobs", "job", "apply", "join-us", "joinus", "openings", "opportunities",
                    "employment", "search", "work-with-us", "positions", "vacancies", "en", "us"}
_DIGITS = re.compile(r"\d{4,}")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
_HEX = re.compile(r"^(?=.*\d)(?=.*[a-f])[0-9a-f]{10,}$", re.I)


def _identifying(segment):
    return bool(_DIGITS.search(segment) or _UUID.search(segment) or _HEX.match(segment))


@dataclass(frozen=True)
class LinkFacts:
    original: str
    key: str            # comparison form (never visited)
    job_specific: bool
    ids: frozenset      # identifier keys this link proves (canonical key + declared patterns)
    generic: bool = False  # a careers page, search page or shared form: names no posting


def link_facts(url, patterns=()):
    if not url or not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower()
    try:
        port = parts.port
    except ValueError:
        return None
    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    segments = [s for s in path.split("/") if s]
    if len(segments) >= 2 and segments[-1].lower() in ("apply", "application") and _identifying(segments[-2]):
        segments = segments[:-1]
        path = "/" + "/".join(segments)
    drop = set(TRACKING)
    for prefix, names in PROVIDER_TRACKING.items():
        if host.startswith(prefix) or ("." + prefix) in host:
            drop |= names
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_") and k.lower() not in drop)
    fragment = parts.fragment
    if fragment and not (fragment.startswith(("/", "!")) or re.search(r"\d", fragment)):
        fragment = ""
    key = netloc + path + ("?" + urlencode(query) if query else "") + ("#" + fragment if fragment else "")
    specific = any(_identifying(s) for s in segments) or \
        any(k.lower() in JOB_ID_PARAMS and v.strip() for k, v in query) or bool(fragment and re.search(r"\d", fragment))
    if specific and segments and all(s.lower() in GENERIC_SEGMENTS for s in segments) and not query and not fragment:
        specific = False
    generic = not query and not fragment and all(s.lower() in GENERIC_SEGMENTS for s in segments)
    ids = {"link:" + key} if specific else set()
    for pattern in patterns:
        found = _pattern_id(pattern, host, path, query)
        if found:
            ids.add(f"pattern:{pattern['name']}:{found}")
    return LinkFacts(original=url, key=key, job_specific=specific, ids=frozenset(ids), generic=generic)


def _pattern_id(pattern, host, path, query):
    if "host" in pattern and not re.search(pattern["host"], host):
        return None
    if "path" in pattern:
        match = re.search(pattern["path"], path)
        return match.group(1) if match else None
    if "query" in pattern:
        for name, value in query:
            if name.lower() == pattern["query"].lower():
                match = re.search(pattern.get("value", r"^(.+)$"), value)
                if match:
                    return match.group(1)
    return None


# ---------------------------------------------------------------------------
# Identifiers, employment, salary, dates
# ---------------------------------------------------------------------------

_ID_TEXT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")


def clean_identifier(value):
    """A provider job id or requisition id as text, or None (never invented)."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text or not _ID_TEXT.match(text):
        return None
    return text


def requisition_key(value):
    text = clean_identifier(value)
    return re.sub(r"[^0-9a-z]", "", text.casefold()) if text else None


def schedule_class(value):
    text = fold(value)
    if re.search(r"part", text):
        return "part_time"
    if re.search(r"full", text):
        return "full_time"
    return None


def salary_range(minimum, maximum):
    numbers = [v for v in (minimum, maximum) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0]
    if not numbers:
        return None
    return (min(numbers), max(numbers))


def posted_day(value):
    """Days since 2000-01-01 of an ISO date, or None."""
    from datetime import date
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(value or ""))
    if not match:
        return None
    try:
        return (date(int(match.group(1)), int(match.group(2)), int(match.group(3))) - date(2000, 1, 1)).days
    except ValueError:
        return None
