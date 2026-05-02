from pydantic import BaseModel, Field
from typing import List, Optional


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    stream: bool = False


class Source(BaseModel):
    id: str
    content: str
    score: float
    title: Optional[str] = None
    url: Optional[str] = None
    metadata: Optional[dict] = None


class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]
    model: str


class Document(BaseModel):
    id: str
    content: str
    title: Optional[str] = None
    url: Optional[str] = None
    metadata: Optional[dict] = None


class IndexRequest(BaseModel):
    documents: List[Document] = Field(..., min_length=1)


class IndexResponse(BaseModel):
    message: str
    indexed_count: int


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"
