from typing import List
from pydantic import BaseModel, Field, field_validator


class BulletRewrite(BaseModel):
    original: str = ""
    improved: str = ""
    why: str = ""


class MatchReport(BaseModel):
    """Structured result returned by the model, validated by pydantic."""

    score: int = Field(0, description="Overall fit, 0-100")
    verdict: str = ""
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    strengths: List[str] = []
    gaps: List[str] = []
    keywords_to_add: List[str] = []
    bullet_rewrites: List[BulletRewrite] = []
    summary: str = ""

    @field_validator("score", mode="before")
    @classmethod
    def _clamp_score(cls, v):
        try:
            v = int(round(float(v)))
        except (TypeError, ValueError):
            return 0
        return max(0, min(100, v))

    @property
    def band(self) -> str:
        if self.score >= 80:
            return "Strong match"
        if self.score >= 60:
            return "Good match"
        if self.score >= 40:
            return "Partial match"
        return "Weak match"
