from pydantic import BaseModel, Field


class RagSearchRequestDto(BaseModel):
    query: str = Field(min_length=1)
    user_email: str = Field(min_length=1)
    user_groups: list[str] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=50)


class RagChunkDto(BaseModel):
    chunk_id: str
    doc_id: str
    doc_name: str
    page_number: int
    text: str
    web_url: str


class RagSearchResponseDto(BaseModel):
    chunks: list[RagChunkDto]


class RagAnswerResponseDto(BaseModel):
    answer: str
    citations: list[RagChunkDto]
