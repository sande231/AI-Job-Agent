from typing import Literal, Optional

from pydantic import BaseModel, Field


# Statuses a job may be saved with directly. Phase 3B: until then any
# text was accepted.
DiscoveredStatus = Literal["Discovered", "Review", "Needs review", "Low match", "Saved", "Applied"]


class DiscoveredJob(BaseModel):
    title: str
    company: str
    description: str

    location: Optional[str] = None
    job_url: Optional[str] = None
    source: Optional[str] = None

    # A whole number from 0 to 100 (Phase 3B: 500, -1, 80.5, "80" or
    # true are rejected with 422 instead of being stored).
    match_score: Optional[int] = Field(default=None, ge=0, le=100, strict=True)

    status: DiscoveredStatus = "Discovered"
