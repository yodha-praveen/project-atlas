from pydantic import BaseModel

from app.schemas.common import UTCDatetime
from app.schemas.opportunity import OpportunityResponse


class SavedOpportunityResponse(BaseModel):
    saved_at: UTCDatetime
    opportunity: OpportunityResponse