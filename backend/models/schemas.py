from pydantic import BaseModel, Field
from typing import Optional, List, Any, Union
from datetime import datetime
from uuid import UUID


# Document schemas
class DocumentBase(BaseModel):
    filename: str
    original_name: str
    file_type: str
    file_size: int
    page_count: Optional[int] = None


class DocumentCreate(DocumentBase):
    pass


class DocumentResponse(DocumentBase):
    id: UUID
    upload_date: datetime
    status: str
    metadata: Optional[dict] = Field(default=None, alias="doc_metadata")

    class Config:
        from_attributes = True
        populate_by_name = True


class DocumentStatusResponse(BaseModel):
    id: UUID
    status: str
    message: Optional[str] = None


# Chat session schemas
class ChatSessionCreate(BaseModel):
    title: Optional[str] = None
    document_ids: Optional[List[UUID]] = None
    project_id: Optional[UUID] = None


class ChatSessionResponse(BaseModel):
    id: UUID
    project_id: Optional[UUID] = None
    created_at: datetime
    title: Optional[str] = None
    message_count: int = 0
    preview: Optional[str] = None  # First user message preview

    class Config:
        from_attributes = True


# Chat message schemas
class SourceReference(BaseModel):
    source_id: Optional[int] = None
    document_id: str
    document_name: str
    page_number: Optional[Union[int, str]] = None
    chunk_text: str


class ChatMessageCreate(BaseModel):
    content: str
    document_ids: List[UUID]


class ChatMessageResponse(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    sources: Optional[List[SourceReference]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionWithMessages(ChatSessionResponse):
    messages: List[ChatMessageResponse] = []
    documents: List[DocumentResponse] = []


# Summary schemas
class SummaryRequest(BaseModel):
    document_ids: List[UUID]
    summary_type: str = "full"  # 'full', 'brief', 'detailed'


class SummaryResponse(BaseModel):
    id: UUID
    document_id: UUID
    summary_type: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


# Add documents to session
class AddDocumentsRequest(BaseModel):
    document_ids: List[UUID]


# Project schemas
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1)
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    document_count: int = 0

    class Config:
        from_attributes = True


class ProjectWithDocuments(ProjectResponse):
    documents: List[DocumentResponse] = []
