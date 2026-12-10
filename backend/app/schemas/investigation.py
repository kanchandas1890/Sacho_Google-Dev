from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, HttpUrl


class InvestigationStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class InvestigationStage(str, Enum):
    QUEUED = "queued"
    EXTRACTING = "extracting"
    RESEARCHING = "researching"
    ANALYZING = "analyzing"
    REPORTING = "reporting"
    DONE = "done"


class InputType(str, Enum):
    TEXT = "text"
    URL = "url"
    IMAGE = "image"


class Language(str, Enum):
    EN = "en"
    NE = "ne"


class Verdict(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    MISLEADING = "MISLEADING"
    UNVERIFIED = "UNVERIFIED"


class Stance(str, Enum):
    SUPPORTING = "supporting"
    CONTRADICTING = "contradicting"
    CONTEXTUAL = "contextual"
    INCONCLUSIVE = "inconclusive"


class SourceType(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"


class Claim(BaseModel):
    claim: str
    verdict: Verdict
    confidence: float = Field(ge=0.0, le=1.0, description="system assessment, not a calibrated probability")
    explanation: str
    evidence_ids: List[str]

    model_config = {"extra": "forbid"}


class Evidence(BaseModel):
    id: str
    title: str
    source: str
    domain: str
    url: str
    stance: Stance
    published_at: Optional[str] = None
    retrieved_at: Optional[str] = None
    page_retrieved: bool
    excerpt: str
    reason: str
    source_type: SourceType
    source_tier: Optional[str] = None

    model_config = {"extra": "forbid"}


class InvestigationReport(BaseModel):
    investigation_id: str
    status: InvestigationStatus
    stage: InvestigationStage
    input_type: InputType
    language: Language
    original_input: str
    claims: List[Claim] = Field(default_factory=list)
    evidence: List[Evidence] = Field(default_factory=list)
    summary: str = ""
    limitations: List[str] = Field(default_factory=list)
    created_at: str
    error: Optional[str] = None

    model_config = {"extra": "forbid"}


class TextInvestigateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="Text to investigate (max 5000 characters)")
    language: Language = Language.EN


class UrlInvestigateRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="URL to investigate")
    language: Language = Language.EN


class InvestigationCreateResponse(BaseModel):
    investigation_id: str


class InvestigationListItem(BaseModel):
    id: str
    investigation_id: str
    summary: str
    first_claim_verdict: Optional[str] = None
    created_at: str
