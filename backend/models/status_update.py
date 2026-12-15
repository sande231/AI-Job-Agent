from pydantic import BaseModel, field_validator

from models.application import validate_application_status


class StatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def check_status(cls, value):
        return validate_application_status(value)
