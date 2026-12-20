"""
Request bodies for the person's Phase 4B duplicate decisions.
extra="forbid": unknown fields are refused (422). Ids are saved job ids.
"""

from typing import List

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DuplicateJobsRequest(BaseModel):
    """Group selected jobs, or mark them as different jobs (2 to 20)."""
    model_config = ConfigDict(extra="forbid")

    job_ids: List[int] = Field(min_length=2, max_length=20)

    @field_validator("job_ids")
    @classmethod
    def distinct_positive(cls, value):
        if any(job_id <= 0 for job_id in value):
            raise ValueError("job ids are positive numbers")
        if len(set(value)) != len(value):
            raise ValueError("each job once")
        return value


class DuplicateJobRequest(BaseModel):
    """Separate one posting from its group, or choose it as the one shown."""
    model_config = ConfigDict(extra="forbid")

    job_id: int = Field(gt=0)
