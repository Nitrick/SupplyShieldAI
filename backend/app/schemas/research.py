
from pydantic import BaseModel, Field


class ResearchChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=8000)
    history: list[dict[str, str]] = Field(
        default_factory=list,
        max_length=20
    )
    use_uploaded_data: bool = True
    use_public_research: bool = True


class ResearchSource(BaseModel):
    source_type: str
    title: str
    url: str | None = None
    filename: str | None = None
    page_number: int | None = None
    excerpt: str


class ResearchChatResponse(BaseModel):
    answer: str
    sources: list[ResearchSource]
    research_status: dict[str, str]
    model: str
