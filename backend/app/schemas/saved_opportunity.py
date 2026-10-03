from datetime import datetime

from pydantic import BaseModel

from app.schemas.opportunity import OpportunityResponse


class SavedOpportunityResponse(BaseModel):
    saved_at: datetime
    opportunity: OpportunityResponse