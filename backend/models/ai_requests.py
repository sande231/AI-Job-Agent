"""
Request body for previewing an AI request before it is confirmed (Phase
3G.1). Nothing is sent to the AI by the preview: it returns what would be
sent, the privacy choices applied and a consent key for exactly that
content. extra="forbid": any other field is refused.
"""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AiRequestPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str = Field(max_length=40)
    application_id: Optional[int] = Field(default=None, ge=1)
    round_id: Optional[int] = Field(default=None, ge=1)
    # The summary draft to improve (may be unsaved); summary only.
    text: Optional[str] = Field(default=None, max_length=5000)
    categories: Optional[List[str]] = Field(default=None, max_length=10)
