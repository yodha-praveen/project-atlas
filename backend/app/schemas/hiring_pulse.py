from typing import Literal

from pydantic import BaseModel

PulseStatus = Literal["active_hiring", "steady", "aging", "ghost_risk", "closed"]


class PostingPulseResponse(BaseModel):
    opportunity_id: int
    status: PulseStatus
    label: str
    detail: str
    age_days: int | None
    company_open_roles: int
    company_recent_30d: int
    company_closed_30d: int
