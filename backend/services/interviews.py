"""
Interviews (Phase 2E): what may be stored about an interview and its
preparation, and the rules every write goes through.

Rules:
- An interview round belongs to an application that was really submitted
  (never Saved / Preparing). Scheduling one never marks an application as
  submitted.
- Dates are the user's local wall-clock time: "YYYY-MM-DD HH:MM:SS", or
  "YYYY-MM-DD" when no time is known yet (no time is ever invented). The
  IANA time zone the time was entered in is kept with it.
- Nothing is decided for the user: a past interview is never marked
  completed, and an outcome is only what the user recorded.
- Practice answers are the user's own text. AI suggestions are stored
  separately and never overwrite them. Answers about private topics
  (work authorization, visa, salary, ...) are not stored, as in Phase 2D.
- Notes, meeting links, locations and interviewer details are never sent
  to the AI (see main.py: the prompts only get the job and the profile).
"""

import json
import re
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from services.ai_service import USER_INPUT_REQUIRED, SENSITIVE_TOPIC_PATTERNS
from services.claim_guard import guard_personal_claims, replacement_warning
from services.interview_dates import has_passed, is_upcoming, parse_interview_date


INTERVIEW_TYPES = ("phone_screen", "video", "onsite", "technical", "behavioral", "panel", "case", "other")
ROUND_STATES = ("scheduled", "completed", "cancelled")
OUTCOMES = ("awaiting", "next_round", "offer", "not_selected", "withdrew", "unknown")

QUESTION_CATEGORIES = ("intro", "behavioral", "situational", "technical", "role_specific", "resume", "project", "ask")
QUESTION_SOURCES = ("user", "starter", "ai")
STAR_PARTS = ("situation", "task", "action", "result")

# Maximum lengths (characters) of stored text.
LIMITS = {
    "round_label": 80,
    "location": 300,
    "meeting_link": 500,
    "interviewer_details": 1000,
    "notes": 5000,
    "questions_asked": 5000,
    "topics_to_improve": 5000,
    "next_steps": 2000,
    "thank_you_draft": 5000,
    "question": 300,
    "hint": 600,
    "ai_suggestion": 3000,
    "answer": 8000,
    "interviewer_response": 5000,
    "star_part": 2000,
}

HISTORY_LIMIT = 20
QUESTIONS_PER_APPLICATION = 200

DATE_FORMAT = "%Y-%m-%d"
DATE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# The interview readiness checklist. Optional items may be marked "not
# applicable" and then never count against the progress. Only the item
# states are stored, never any answer text.
CHECKLIST_ITEMS = (
    {"id": "review_job", "label": "Review the job description", "optional": False, "section": "research"},
    {"id": "research_company", "label": "Research the company", "optional": False, "section": "research"},
    {"id": "review_resume", "label": "Review your resume", "optional": False, "section": "resume"},
    {"id": "prepare_intro", "label": "Prepare your introduction", "optional": False, "section": "behavioral"},
    {"id": "practice_behavioral", "label": "Practice behavioral questions", "optional": False, "section": "behavioral"},
    {"id": "review_technical", "label": "Review technical topics", "optional": True, "section": "technical"},
    {"id": "prepare_questions", "label": "Prepare questions for the interviewer", "optional": False, "section": "ask"},
    {"id": "confirm_details", "label": "Confirm the meeting details", "optional": False, "section": "overview"},
    {"id": "test_audio_video", "label": "Test microphone and camera", "optional": True, "section": "overview"},
    {"id": "prepare_documents", "label": "Prepare any documents they asked for", "optional": True, "section": "overview"},
)
CHECKLIST_STATES = ("todo", "done", "not_applicable")
_CHECKLIST_BY_ID = {item["id"]: item for item in CHECKLIST_ITEMS}

# Free practice prompts (no AI). They are common interview questions, not
# facts about the candidate or the company.
STARTER_QUESTIONS = (
    ("intro", "Tell me about yourself.", "Keep it to about a minute: what you study, one or two experiences that fit this role, and why you applied."),
    ("intro", "Walk me through your resume.", "Go in order and connect each item to what this role needs. Only mention what is on your resume."),
    ("behavioral", "Tell me about a time you worked with a team to finish a project.", "Use STAR: the situation, your task, what you did, and the real result."),
    ("behavioral", "Describe a challenge you faced and how you handled it.", "Pick a real example. Focus on your own actions and what you learned."),
    ("behavioral", "Tell me about a time you made a mistake. What did you learn?", "Be honest, keep it short, and end with what you do differently now."),
    ("behavioral", "Tell me about a time you had to learn something new quickly.", "Say what you learned, how you learned it and how you used it."),
    ("situational", "What would you do if you were stuck on a task and your mentor was not available?", "Explain the steps you would take on your own first, and when you would ask someone else."),
    ("situational", "How would you handle two deadlines on the same day?", "Talk about how you would prioritize and communicate."),
    ("technical", "How do you approach debugging a problem you have not seen before?", "Describe your steps: reproduce, narrow down, test a fix, check it did not break anything."),
    ("technical", "Explain a technical concept from your coursework to someone without a technical background.", "Choose something you know well and use a simple comparison."),
    ("role_specific", "Why are you interested in this role?", "Connect the job description to your real interests and experience."),
    ("role_specific", "What do you hope to learn in this position?", "Name skills from the job description you want to grow."),
    ("resume", "Which experience on your resume best prepares you for this role?", "Pick one item and link it to two or three requirements of the job."),
    ("project", "Walk me through a project you are proud of: your role, your decisions and the result.", "Explain the problem, what you built, one decision you made and the real outcome."),
    ("ask", "What does a typical day look like for someone in this role?", "Listen for the tools and tasks you would work with."),
    ("ask", "How is success measured for this position in the first few months?", "Shows you care about doing well; helps you understand expectations."),
    ("ask", "What do you enjoy most about working on this team?", "A friendly question that tells you about the team's culture."),
    ("ask", "What are the next steps in the interview process?", "Useful at the end of any interview."),
)


class InterviewValidationError(ValueError):
    """A value that may not be stored. The message never echoes user text."""

    def __init__(self, message, code="invalid_interview", details=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details


# ---------------------------------------------------------------- text

def clean_text(value, field, required=False):
    """NFC-normalised text without control characters, within its limit."""
    if value is None:
        value = ""

    if not isinstance(value, str):
        raise InterviewValidationError("This value must be text.")

    text = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL.sub("", text).strip()
    limit = LIMITS[field]

    if required and not text:
        raise InterviewValidationError("This field cannot be empty.", code="empty_value")

    if len(text) > limit:
        raise InterviewValidationError(
            f"Too long ({len(text)} characters; at most {limit}).",
            code="value_too_long",
            details=[{"field": field, "limit": limit}],
        )

    return text


def clean_meeting_link(value):
    """'' or an http(s) link. Never logged or sent to the AI."""
    text = clean_text(value, "meeting_link")

    if not text:
        return ""

    if re.search(r"\s", text) or not re.match(r"^https?://[^/\s]+", text, re.IGNORECASE):
        raise InterviewValidationError(
            "The meeting link must start with https:// (or http://) and contain no spaces.",
            code="invalid_meeting_link",
        )

    return text


def sensitive_topics(text):
    return sorted({topic for topic, pattern in SENSITIVE_TOPIC_PATTERNS.items() if re.search(pattern, text or "", re.IGNORECASE)})


def check_professional_answer(text):
    """Same rule as Phase 2D answers: private topics are never stored."""
    if USER_INPUT_REQUIRED.lower() in (text or "").lower():
        raise InterviewValidationError(
            "This answer still says USER INPUT REQUIRED. Write the answer yourself before saving.",
            code="answer_incomplete",
        )

    topics = sensitive_topics(text)

    if topics:
        raise InterviewValidationError(
            "This answer mentions " + ", ".join(topics) + ". Answers about private topics are not "
            "saved: remove that part and answer it yourself in the interview.",
            code="sensitive_content",
            details=[{"topics": topics}],
        )


# ---------------------------------------------------------------- dates

def parse_day(value, field="date"):
    try:
        day = datetime.strptime((value or "").strip(), DATE_FORMAT).date()
    except ValueError:
        raise InterviewValidationError(f"Enter the {field} as YYYY-MM-DD.", code="invalid_date")

    if not 2000 <= day.year <= 2100:
        raise InterviewValidationError(f"Please check the year of the {field}.", code="invalid_date")

    return day


def valid_time_zone(value):
    """An IANA time zone name, or None."""
    if value is None or not str(value).strip():
        return None

    name = str(value).strip()

    if len(name) > 64:
        raise InterviewValidationError("Unknown time zone.", code="invalid_time_zone")

    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise InterviewValidationError("Unknown time zone.", code="invalid_time_zone")

    return name


def schedule_value(scheduled_date, scheduled_time):
    """
    The stored value: "YYYY-MM-DD HH:MM:SS", "YYYY-MM-DD" (time not known
    yet) or None (date not scheduled yet).
    """
    if scheduled_date is None or not str(scheduled_date).strip():
        if scheduled_time:
            raise InterviewValidationError("Choose a date for this time.", code="invalid_date")
        return None

    day = parse_day(scheduled_date, "interview date")

    if scheduled_time is None or not str(scheduled_time).strip():
        return day.strftime(DATE_FORMAT)

    try:
        clock = datetime.strptime(str(scheduled_time).strip(), "%H:%M").time()
    except ValueError:
        raise InterviewValidationError("Enter the time as HH:MM (24-hour clock).", code="invalid_time")

    return datetime.combine(day, clock).strftime(DATE_TIME_FORMAT)


def local_wall_time(value, time_zone=None):
    """
    The stored value as this computer's local wall time (what reminders
    and GET /interviews/upcoming read). A time entered in another time
    zone is converted, including daylight saving; a date without a time
    stays a date.
    """
    moment = parse_interview_date(value)

    if moment is None:
        return None

    if not moment.has_time:
        return moment.when.strftime(DATE_FORMAT)

    when = moment.when

    if time_zone:
        try:
            when = when.replace(tzinfo=ZoneInfo(time_zone)).astimezone().replace(tzinfo=None)
        except (ZoneInfoNotFoundError, ValueError):
            pass

    return when.strftime(DATE_TIME_FORMAT)


def legacy_schedule(value):
    """An older application.interview_date as a stored round value, or None."""
    moment = parse_interview_date(value)

    if moment is None:
        return None

    return moment.when.strftime(DATE_TIME_FORMAT if moment.has_time else DATE_FORMAT)


def has_happened(value, time_zone=None, now=None):
    """True once the interview's time (or, without a time, its day) has come."""
    moment = parse_interview_date(local_wall_time(value, time_zone) or "")

    if moment is None:
        return False

    now = now or datetime.now()

    if moment.has_time:
        return moment.when <= now

    return moment.when.date() <= now.date()


def current_round(rounds, now=None):
    """
    The round whose date the application record shows:
    1. the next scheduled round still to come,
    2. else the most recent scheduled round that has passed (no outcome yet),
    3. else the most recent completed round.
    Cancelled rounds never count. None when no round has a usable date.
    """
    now = now or datetime.now()
    dated = []

    for item in rounds:
        if item["state"] == "cancelled" or not item.get("scheduled_at"):
            continue
        local = local_wall_time(item["scheduled_at"], item.get("time_zone"))
        moment = parse_interview_date(local or "")
        if moment is None:
            continue
        dated.append((moment, item))

    upcoming = [(m, item) for m, item in dated if item["state"] == "scheduled" and is_upcoming(m, now)]
    if upcoming:
        return min(upcoming, key=lambda pair: (pair[0].when, pair[1]["round_number"]))[1]

    passed = [(m, item) for m, item in dated if item["state"] == "scheduled" and has_passed(m, now)]
    if passed:
        return max(passed, key=lambda pair: (pair[0].when, pair[1]["round_number"]))[1]

    completed = [(m, item) for m, item in dated if item["state"] == "completed"]
    if completed:
        return max(completed, key=lambda pair: (pair[0].when, pair[1]["round_number"]))[1]

    return None


def application_date_for(rounds, now=None):
    """What applications.interview_date should say for these rounds (or None)."""
    item = current_round(rounds, now)
    return local_wall_time(item["scheduled_at"], item.get("time_zone")) if item else None


def same_moment(first, second):
    """Two stored interview date texts mean the same date and time."""
    a = parse_interview_date(first or "")
    b = parse_interview_date(second or "")
    return a is not None and b is not None and a == b


# ---------------------------------------------------------------- checklist

def validate_checklist(values):
    if not isinstance(values, dict):
        raise InterviewValidationError("The checklist must be a set of items.", code="invalid_checklist")

    cleaned = {}

    for item_id, state in values.items():
        item = _CHECKLIST_BY_ID.get(item_id)

        if item is None:
            raise InterviewValidationError("Unknown checklist item.", code="invalid_checklist")

        if state not in CHECKLIST_STATES:
            raise InterviewValidationError("A checklist item can be to do, done or not applicable.", code="invalid_checklist")

        if state == "not_applicable" and not item["optional"]:
            raise InterviewValidationError(f"'{item['label']}' is required and cannot be marked not applicable.", code="invalid_checklist")

        if state != "todo":
            cleaned[item_id] = state

    return cleaned


def checklist_progress(values):
    """Preparation progress from the real item states. Not an outcome."""
    values = values or {}
    counted = [item for item in CHECKLIST_ITEMS if values.get(item["id"]) != "not_applicable"]
    done = sum(1 for item in counted if values.get(item["id"]) == "done")
    total = len(counted)
    return {"done": done, "total": total, "percent": round(done * 100 / total) if total else 0}


# ---------------------------------------------------------------- questions

def question_key(text):
    """Duplicates differ only in case, spacing or end punctuation."""
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def validate_category(value):
    if value not in QUESTION_CATEGORIES:
        raise InterviewValidationError("Unknown question category.", code="invalid_category")
    return value


def clean_star(value):
    if value is None:
        return {}

    if not isinstance(value, dict) or any(key not in STAR_PARTS for key in value):
        raise InterviewValidationError("The STAR answer has unknown parts.", code="invalid_star")

    star = {}

    for key in STAR_PARTS:
        text = clean_text(value.get(key), "star_part")
        if text:
            star[key] = text

    return star


def star_text(star):
    return "\n".join(star.get(key, "") for key in STAR_PARTS)


_NUMBER = re.compile(r"\b\d[\d,.]*\s*%|\$\s?\d[\d,.]*|\b\d{2,}[\d,.]*\b")


def unverified_numbers(text, resume_text):
    """Numbers in an AI suggestion that do not appear in the resume text."""
    resume = (resume_text or "").replace(",", "")
    found = []

    for match in _NUMBER.finditer(text or ""):
        token = match.group(0).strip()
        digits = re.sub(r"[^\d.]", "", token).strip(".")
        # A bare year such as 2024 is a date, not a claim ($2,000 is not).
        if re.fullmatch(r"(19|20)\d\d", token):
            continue
        if digits and digits not in resume and token not in found:
            found.append(token)

    return found


def sanitize_generated_questions(result, resume_text, allowed_categories=QUESTION_CATEGORIES, per_category=5, context_text=""):
    """
    The AI's questions, made safe to store:
    - only known categories and plain text within the limits,
    - no question or suggestion about a private topic (dropped),
    - sentences with personal claims the resume and profile do not
      support (results, numbers, employers, titles, degrees,
      certifications, awards, length of experience, leadership,
      technologies, dates) are removed, with a warning. The job
      (context_text) may be mentioned but is never evidence.
      Technical facts ("COUNT(*) > 1") are not changed.
    Returns (questions, dropped_count).
    """
    items = result.get("questions") if isinstance(result, dict) else None

    if not isinstance(items, list):
        return [], 0

    kept = []
    seen = set()
    counts = {}
    dropped = 0

    for item in items:
        if not isinstance(item, dict):
            dropped += 1
            continue

        category = item.get("category")
        question = item.get("question")

        if category not in allowed_categories or not isinstance(question, str):
            dropped += 1
            continue

        try:
            question = clean_text(question, "question", required=True)
            hint = clean_text(item.get("hint") if isinstance(item.get("hint"), str) else "", "hint")
            suggestion = clean_text(item.get("suggested_answer") if isinstance(item.get("suggested_answer"), str) else "", "ai_suggestion")
        except InterviewValidationError:
            dropped += 1
            continue

        if sensitive_topics(" ".join((question, hint, suggestion))):
            dropped += 1
            continue

        key = (category, question_key(question))

        if not key[1] or key in seen or counts.get(category, 0) >= per_category:
            dropped += 1
            continue

        seen.add(key)
        counts[category] = counts.get(category, 0) + 1
        warnings = []
        # Sentences claiming results, employers, degrees and the like that
        # the candidate's material does not support are removed.
        suggestion, replacements = guard_personal_claims(suggestion, resume_text, context_text)
        warning = replacement_warning(replacements)

        if warning:
            warnings.append(warning)

        kept.append({"category": category, "question": question, "hint": hint, "ai_suggestion": suggestion, "ai_warnings": warnings})

    return kept, dropped


def history_entry(previous, new, time_zone, stamp, previous_time_zone=None):
    """One reschedule: the old and new stored values and their time zones."""
    return {
        "from": previous,
        "from_time_zone": previous_time_zone,
        "to": new,
        "time_zone": time_zone,
        "changed_at": stamp,
    }


def load_json(value, fallback):
    try:
        data = json.loads(value) if value else fallback
    except (TypeError, ValueError):
        return fallback
    return data if isinstance(data, type(fallback)) else fallback


def today():
    return date.today()
