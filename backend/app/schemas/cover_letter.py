from typing import Literal

from pydantic import BaseModel, Field, field_validator


CoverLetterTone = Literal["concise", "storytelling", "technical"]


class CoverLetterRequest(BaseModel):
    tone: CoverLetterTone = "concise"
    custom_note: str | None = Field(default=None, max_length=500)


class CoverLetterResponse(BaseModel):
    subject_line: str
    why_us_answer: str
    cover_letter: str
    key_proof_points: list[str] = []

    @field_validator("subject_line", "why_us_answer", "cover_letter", mode="before")
    @classmethod
    def clean_text(cls, value):
        return str(value or "").strip()

    @field_validator("key_proof_points", mode="before")
    @classmethod
    def clean_points(cls, value):
        if not isinstance(value, list):
            return []
        return [
            str(item).strip()[:240]
            for item in value
            if item is not None and str(item).strip()
        ][:6]
