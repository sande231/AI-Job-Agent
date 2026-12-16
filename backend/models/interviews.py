"""
Request bodies for interviews (Phase 2E).

extra="forbid": any field not listed here is refused (422). The length
limits here are generous upper bounds; services/interviews.py applies the
real limits with a clear message.
"""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class RoundFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # "YYYY-MM-DD"; empty = not scheduled yet. Time "HH:MM"; empty = not known yet.
    scheduled_date: Optional[str] = Field(default=None, max_length=20)
    scheduled_time: Optional[str] = Field(default=None, max_length=10)
    time_zone: Optional[str] = Field(default=None, max_length=80)
    interview_type: Optional[str] = Field(default=None, max_length=30)
    round_label: Optional[str] = Field(default=None, max_length=400)
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=600)
    location: Optional[str] = Field(default=None, max_length=1000)
    meeting_link: Optional[str] = Field(default=None, max_length=1000)
    interviewer_details: Optional[str] = Field(default=None, max_length=3000)
    notes: Optional[str] = Field(default=None, max_length=12000)


class RoundCreate(RoundFields):
    # The user agreed that the application status changes to Interview.
    confirm_status_change: bool = False
    # When the application already has an interview date saved without
    # details: keep it as its own earlier round, or replace it.
    existing_date: Optional[Literal["keep", "replace"]] = None


class RoundUpdate(RoundFields):
    expected_revision: int = Field(ge=1)
    state: Optional[Literal["scheduled", "completed"]] = None
    outcome: Optional[str] = Field(default=None, max_length=30)
    questions_asked: Optional[str] = Field(default=None, max_length=12000)
    topics_to_improve: Optional[str] = Field(default=None, max_length=12000)
    follow_up_date: Optional[str] = Field(default=None, max_length=20)
    next_steps: Optional[str] = Field(default=None, max_length=6000)
    thank_you_draft: Optional[str] = Field(default=None, max_length=12000)


class RoundCancel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    confirm: bool = False


class SyncDate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool = False


class InterviewChecklistUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    checklist: Dict[str, str]


class QuestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(max_length=30)
    question: str = Field(max_length=1000)
    hint: str = Field(default="", max_length=2000)


class StarterQuestions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    categories: Optional[List[str]] = Field(default=None, max_length=10)


class QuestionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    question: Optional[str] = Field(default=None, max_length=1000)
    answer: Optional[str] = Field(default=None, max_length=20000)
    star: Optional[Dict[str, str]] = None
    practiced: Optional[bool] = None
    # Questions to ask the interviewer only (category "ask").
    saved_for_interview: Optional[bool] = None
    priority: Optional[bool] = None
    asked: Optional[bool] = None
    interviewer_response: Optional[str] = Field(default=None, max_length=20000)


class GenerateQuestions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    categories: Optional[List[str]] = Field(default=None, max_length=10)
    # The round the questions are for (its type and label only are used).
    round_id: Optional[int] = Field(default=None, ge=1)
