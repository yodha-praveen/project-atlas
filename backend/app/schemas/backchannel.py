from pydantic import BaseModel


class BackchannelTarget(BaseModel):
    role_title: str
    why_reach_out: str
    linkedin_search_url: str
    xray_search_url: str = ""


class BackchannelResponse(BaseModel):
    opportunity_id: int
    company_name: str
    targets: list[BackchannelTarget]
    linkedin_dm: str
    cold_email_subject: str
    cold_email_body: str
