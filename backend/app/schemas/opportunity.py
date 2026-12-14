from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import UTCDatetime

OpportunityType = Literal["internship", "job"]
WorkMode = Literal["remote", "hybrid", "onsite"]
ExperienceLevel = Literal["fresher", "experienced"]


class OpportunityCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    company_name: str = Field(min_length=1, max_length=255)
    opportunity_type: OpportunityType
    location: str | None = Field(default=None, max_length=255)
    work_mode: WorkMode | None = None
    description: str | None = None
    source_url: str | None = Field(default=None, max_length=2048)
    application_url: str = Field(min_length=1, max_length=2048)
    posted_date: date | None = None
    startup_id: int | None = None


class OpportunityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    opportunity_type: OpportunityType | None = None
    location: str | None = Field(default=None, max_length=255)
    work_mode: WorkMode | None = None
    description: str | None = None
    source_url: str | None = Field(default=None, max_length=2048)
    application_url: str | None = Field(default=None, min_length=1, max_length=2048)
    posted_date: date | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        required = ("title", "company_name", "opportunity_type", "application_url")
        for field_name in required:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class OpportunityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: str
    opportunity_type: OpportunityType
    location: str | None
    work_mode: WorkMode | None
    description: str | None
    source_url: str | None
    application_url: str
    posted_date: date | None
    startup_id: int | None
    closed_at: UTCDatetime | None


class ExternalJobImportRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    title: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    opportunity_type: OpportunityType | None = None
    location: str | None = Field(default=None, max_length=255)
    work_mode: WorkMode | None = None
    description: str | None = None


class ExternalJobImportResponse(BaseModel):
    opportunity: OpportunityResponse
    already_existed: bool = False