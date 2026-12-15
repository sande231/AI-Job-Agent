"""
Skills found in resume text. See services/skill_catalog.py for the
list of known skills and the rules that prevent false matches.
"""

from services.skill_catalog import detect_skills


def extract_skills(resume_text: str):
    return detect_skills(resume_text)
