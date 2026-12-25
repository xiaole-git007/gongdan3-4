from settings import *
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator


class Base(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Product(Base):
    product_id: str | None
    product_model: str | None
    product_type: str
    batch_id: str | None
    pairing_type: Literal["synthetic", "standalone", "incomplete"]


class Evidence(Base):
    id: str
    title: str
    section: str
    location: str
    text: str
    doc: str
    version: str


class Cause(Base):
    hypothesis: str
    citation: str
    observed: str


class Report(Base):
    inspection_id: str
    product_info: Product
    inspection_time: str | None
    generated_at: str
    run_id: str
    inspection_summary: str
    visual_findings: list[dict]
    measurement_findings: list[dict]
    audio_findings: list[dict]
    fusion_result: dict
    quality_level: Literal["OK", "NG", "REVIEW"]
    possible_causes: list[Cause]
    evidence_sources: list[Evidence]
    confidence_score: float = Field(ge=0, le=1)
    handling_suggestion: str
    review_required: bool
    reasons: list[str]
    versions: dict
    review_history: list[dict]

    @model_validator(mode="after")
    def guard(self):
        if (
            self.reasons
            or self.confidence_score < 0.8
            or self.quality_level == "REVIEW"
        ) and not self.review_required:
            raise ValueError("不允许跳过复核")
        if self.quality_level == "OK" and (
            not all(
                [
                    self.visual_findings,
                    self.measurement_findings,
                    self.audio_findings,
                    self.evidence_sources,
                ]
            )
            or self.fusion_result.get("quality_status") != "OK"
            or self.confidence_score < 0.8
        ):
            raise ValueError("证据不足")
        if any(
            c.citation not in {d.id for d in self.evidence_sources}
            for c in self.possible_causes
        ):
            raise ValueError("缺引用")
        return self


class Job(Base):
    inspection_id: str = Field(pattern=r"^(SIM-TEST-[0-9]{4}|MEASURE|MISSING|UNKNOWN)$")
    live: bool = False
    note: str = Field(default="", max_length=500)


class Review(Base):
    reviewer: str = Field(min_length=1, max_length=60)
    opinion: str = Field(min_length=3, max_length=1200)
    conclusion: Literal["复测", "维持拦截", "申请进一步核验", "模拟判定一致"]
    revision: int = Field(ge=0)


if __name__ == "__main__":
    write("schemas/diagnosis.json", Report.model_json_schema())
