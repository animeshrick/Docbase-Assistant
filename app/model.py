from pydantic import BaseModel, Field

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)

class SourceItem(BaseModel):
    source_file: str
    page_start: int
    page_end: int
    similarity: float
    section_heading: str  # the heading the chunk stands under, or "(no heading)"
    excerpt: str          # the first part of the chunk text, so the reader can see what was used

class AskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
