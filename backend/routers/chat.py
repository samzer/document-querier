import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from db.database import get_db
from models.db_models import ChatSession, ChatMessage, Document
from models.schemas import (
    ChatSessionCreate,
    ChatSessionResponse,
    ChatSessionWithMessages,
    ChatMessageCreate,
    ChatMessageResponse,
    AddDocumentsRequest
)
from services.llm_service import generate_streaming_response

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/sessions", response_model=ChatSessionResponse)
async def create_chat_session(
    session_data: ChatSessionCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new chat session."""
    session = ChatSession(
        title=session_data.title or "New Chat",
        project_id=session_data.project_id
    )

    db.add(session)
    await db.commit()
    await db.refresh(session)

    # Add documents if provided
    if session_data.document_ids:
        # Re-fetch session with documents relationship loaded
        result = await db.execute(
            select(ChatSession)
            .options(selectinload(ChatSession.documents))
            .where(ChatSession.id == session.id)
        )
        session = result.scalar_one()

        for doc_id in session_data.document_ids:
            doc_result = await db.execute(
                select(Document).where(Document.id == doc_id)
            )
            doc = doc_result.scalar_one_or_none()
            if doc:
                session.documents.append(doc)

        await db.commit()
        await db.refresh(session)

    return ChatSessionResponse(
        id=session.id,
        project_id=session.project_id,
        created_at=session.created_at,
        title=session.title,
        message_count=0,
        preview=None
    )


@router.get("/sessions/project/{project_id}", response_model=List[ChatSessionResponse])
async def get_project_sessions(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get all chat sessions for a project."""
    result = await db.execute(
        select(ChatSession)
        .options(selectinload(ChatSession.messages))
        .where(ChatSession.project_id == project_id)
        .order_by(ChatSession.created_at.desc())
    )
    sessions = result.scalars().all()

    response = []
    for session in sessions:
        # Get first user message as preview
        preview = None
        for msg in session.messages:
            if msg.role == 'user':
                preview = msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
                break

        response.append(ChatSessionResponse(
            id=session.id,
            project_id=session.project_id,
            created_at=session.created_at,
            title=session.title,
            message_count=len(session.messages),
            preview=preview
        ))

    return response


@router.get("/sessions/{session_id}", response_model=ChatSessionWithMessages)
async def get_chat_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a chat session with its messages and documents."""
    result = await db.execute(
        select(ChatSession)
        .options(selectinload(ChatSession.messages), selectinload(ChatSession.documents))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    return session


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: uuid.UUID,
    message_data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db)
):
    """Send a message and get a streaming response."""
    # Verify session exists
    result = await db.execute(
        select(ChatSession)
        .options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    # Save user message
    user_message = ChatMessage(
        session_id=session_id,
        role='user',
        content=message_data.content
    )
    db.add(user_message)
    await db.commit()

    # Get conversation history
    conversation_history = [
        {"role": msg.role, "content": msg.content}
        for msg in session.messages[-10:]  # Last 10 messages
    ]

    # Convert document IDs to strings
    doc_ids = [str(doc_id) for doc_id in message_data.document_ids]

    async def generate():
        full_response = ""
        sources = []

        async for chunk in generate_streaming_response(
            query=message_data.content,
            document_ids=doc_ids,
            conversation_history=conversation_history
        ):
            yield f"data: {chunk}\n\n"

            # Parse chunk to accumulate response
            import json
            try:
                data = json.loads(chunk)
                if data.get('type') == 'content':
                    full_response += data.get('content', '')
                elif data.get('type') == 'sources':
                    sources = data.get('sources', [])
            except json.JSONDecodeError:
                pass

        # Save assistant message after streaming completes
        assistant_message = ChatMessage(
            session_id=session_id,
            role='assistant',
            content=full_response,
            sources=sources
        )
        db.add(assistant_message)
        await db.commit()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.post("/sessions/{session_id}/documents")
async def add_documents_to_session(
    session_id: uuid.UUID,
    request: AddDocumentsRequest,
    db: AsyncSession = Depends(get_db)
):
    """Add documents to an existing chat session."""
    result = await db.execute(
        select(ChatSession)
        .options(selectinload(ChatSession.documents))
        .where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    for doc_id in request.document_ids:
        result = await db.execute(
            select(Document).where(Document.id == doc_id)
        )
        doc = result.scalar_one_or_none()
        if doc and doc not in session.documents:
            session.documents.append(doc)

    await db.commit()

    return {"message": "Documents added to session"}


@router.get("/sessions", response_model=List[ChatSessionResponse])
async def list_sessions(db: AsyncSession = Depends(get_db)):
    """List all chat sessions."""
    result = await db.execute(
        select(ChatSession).order_by(ChatSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return sessions
