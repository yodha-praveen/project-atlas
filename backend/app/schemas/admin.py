from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FailedSourceItem(BaseModel):
    company_name: str
    provider: str
    board: str
    error: str


class FeedSyncRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trigger: str
    preset: str
    status: str
    sources_total: int
    sources_succeeded: int
    sources_failed: int
    fetched: int
    created: int
    duplicates: int
    closed: int
    failed_sources: list[FailedSourceItem] = []
    started_at: datetime
    finished_at: datetime | None = None


class AdminOverviewResponse(BaseModel):
    total_users: int
    verified_users: int
    total_opportunities: int
    active_opportunities: int
    closed_opportunities: int
    stale_opportunities: int
    total_startups: int
    hiring_startups: int
    total_applications: int
    auto_sync_enabled: bool
    auto_sync_interval_hours: float
    recent_sync_runs: list[FeedSyncRunResponse]


class TriggerSyncRequest(BaseModel):
    preset: str = "india-core"
