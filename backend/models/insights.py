"""
Request bodies for Phase 3F local career trends and AI career insights.
extra="forbid": unknown fields are refused (422).
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class TrendsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # discovered: every saved posting in Discover; applications: postings
    # saved to Applications; current / selected: the ids the page sends
    # (the filtered list, or the jobs the person ticked); career_area: saved
    # postings in one career area.
    scope: Literal["discovered", "applications", "current", "selected", "career_area"] = "discovered"
    ids: Optional[List[int]] = Field(default=None, max_length=5000)
    career_area: Optional[str] = Field(default=None, max_length=80)
