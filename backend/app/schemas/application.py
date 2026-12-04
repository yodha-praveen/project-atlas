from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UTCDatetime
from app.schemas.opportunity import OpportunityResponse

ApplicationStatus = Literal[
    "planned",
    "applied",
    "interviewing",
    "offer",
    "rejected",
    "withdrawn",
]


class ApplicationCreate(BaseModel):
    opportunity_id: int
    status: ApplicationStatus = "applied"
    applied_date: date | None = None
    deadline: date | None = None
    referral_contact: str | None = Field(default=None, max_length=255)
    next_step: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=5000)


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    applied_date: date | None = None
    deadline: date | None = None
    referral_contact: str | None = Field(default=None, max_length=255)
    next_step: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("status")
    @classmethod
    def status_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("status cannot be null")
        return value


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    opportunity_id: int
    status: ApplicationStatus
    applied_date: date | None
    deadline: date | None
    referral_contact: str | None = None
    next_step: str | None = None
    notes: str | None
    created_at: UTCDatetime
    updated_at: UTCDatetime
    opportunity: OpportunityResponse | None = None