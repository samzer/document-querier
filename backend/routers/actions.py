import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.database import get_db
from models.db_models import Summary, Document
from models.schemas import SummaryRequest, SummaryResponse
from services.summarizer import summarize_document, summarize_multiple_documents, summarize_with_progress

router = APIRouter(prefix="/api/actions", tags=["actions"])


@router.post("/summarize", response_model=SummaryResponse)
async def summarize_documents(
    request: SummaryRequest,
    db: AsyncSession = Depends(get_db)
):
    """Summarize one or more documents."""
    if not request.document_ids:
        raise HTTPException(status_code=400, detail="No document IDs provided")

    # Verify all documents exist and are ready
    for doc_id in request.document_ids:
        result = await db.execute(
            select(Document).where(Document.id == doc_id)
        )
        doc = result.scalar_one_or_none()

        if not doc:
            raise HTTPException(
                status_code=404,
                detail=f"Document {doc_id} not found"
            )

        if doc.status != 'ready':
            raise HTTPException(
                status_code=400,
                detail=f"Document {doc.original_name} is not ready for summarization"
            )

    # Generate summary
    doc_ids = [str(doc_id) for doc_id in request.document_ids]

    if len(doc_ids) == 1:
        summary_text = await summarize_document(doc_ids[0], request.summary_type)
        primary_doc_id = request.document_ids[0]
    else:
        summary_text = await summarize_multiple_documents(doc_ids, request.summary_type)
        primary_doc_id = request.document_ids[0]  # Use first document as primary

    # Save summary to database
    summary = Summary(
        document_id=primary_doc_id,
        summary_type=request.summary_type,
        content=summary_text
    )

    db.add(summary)
    await db.commit()
    await db.refresh(summary)

    return summary


@router.post("/summarize/stream")
async def summarize_documents_stream(
    request: SummaryRequest,
    db: AsyncSession = Depends(get_db)
):
    """Summarize documents with streaming progress updates."""
    if not request.document_ids:
        raise HTTPException(status_code=400, detail="No document IDs provided")

    # Verify all documents exist and are ready
    doc_names = []
    for doc_id in request.document_ids:
        result = await db.execute(
            select(Document).where(Document.id == doc_id)
        )
        doc = result.scalar_one_or_none()

        if not doc:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")

        if doc.status != 'ready':
            raise HTTPException(status_code=400, detail=f"Document {doc.original_name} is not ready for summarization")

        doc_names.append(doc.original_name)

    # Build document info mapping
    doc_ids = [str(doc_id) for doc_id in request.document_ids]
    doc_info = {str(doc_id): name for doc_id, name in zip(request.document_ids, doc_names)}

    # Use first document name for display, or combine if multiple
    display_name = doc_names[0] if len(doc_names) == 1 else f"{doc_names[0]} (+{len(doc_names) - 1} more)"

    async def generate():
        async for chunk in summarize_with_progress(
            document_ids=doc_ids,
            document_names=doc_info,
            display_name=display_name,
            summary_type=request.summary_type
        ):
            yield f"data: {chunk}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )


@router.get("/summaries/{document_id}", response_model=List[SummaryResponse])
async def get_document_summaries(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get all summaries for a document."""
    result = await db.execute(
        select(Summary)
        .where(Summary.document_id == document_id)
        .order_by(Summary.created_at.desc())
    )
    summaries = result.scalars().all()

    return summaries


@router.get("/summaries", response_model=List[SummaryResponse])
async def list_all_summaries(
    db: AsyncSession = Depends(get_db),
    limit: int = 20
):
    """List recent summaries."""
    result = await db.execute(
        select(Summary)
        .order_by(Summary.created_at.desc())
        .limit(limit)
    )
    summaries = result.scalars().all()

    return summaries
