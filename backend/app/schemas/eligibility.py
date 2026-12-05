from typing import Literal

from pydantic import BaseModel

EligibilityStatus = Literal["eligible", "caution", "unlikely"]
CheckStatus = Literal["pass", "caution", "fail"]


class EligibilityCheck(BaseModel):
    label: str
    status: CheckStatus
    detail: str


class EligibilityResponse(BaseModel):
    opportunity_id: int
    status: EligibilityStatus
    checks: list[EligibilityCheck]
