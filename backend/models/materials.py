"""
Request bodies for application materials (Phase 2D).

extra="forbid": any field not listed here is refused (422) - so private
answer fields such as work_authorization or salary_expectations can never
be sent to, or stored by, these endpoints.
"""

from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_type: str = Field(max_length=40)
    slot: str = Field(default="", max_length=60)
    content: str = Field(max_length=25000)
    review_state: str = Field(default="draft", max_length=20)
    # The untouched AI draft this text started from, kept as version 1 so
    # the original stays separate from the user's edit.
    ai_original: Optional[str] = Field(default=None, max_length=25000)


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    content: Optional[str] = Field(default=None, max_length=25000)
    review_state: Optional[str] = Field(default=None, max_length=20)
    new_version: bool = False


class DocumentRestore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    expected_revision: int = Field(ge=1)


class ChecklistUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    checklist: Dict[str, str]


class GenerateCoverLetter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The cover letter revision the user is looking at (None = none yet).
    # A newer one (another tab) stops the request before the AI is called.
    expected_revision: Optional[int] = Field(default=None, ge=1)
