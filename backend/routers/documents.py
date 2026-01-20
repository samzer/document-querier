import uuid
from typing import List
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from db.database import get_db
from models.db_models import Document
from models.schemas import DocumentResponse, DocumentStatusResponse
from services.document_processor import (
    save_uploaded_file,
    process_document,
    delete_file
)
from services.embedding_service import add_document_chunks, delete_document_chunks

router = APIRouter(prefix="/api/documents", tags=["documents"])

ALLOWED_EXTENSIONS = {'pdf', 'txt', 'docx', 'md'}


def get_file_extension(filename: str) -> str:
    return filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''


async def process_document_background(
    document_id: str,
    filename: str,
    original_name: str,
    file_type: str,
    db: AsyncSession
):
    """Background task to process and index a document."""
    try:
        # Process document
        chunks, page_count = await process_document(filename, file_type)

        # Add chunks to ChromaDB
        chunk_dicts = [
            {
                'text': chunk.text,
                'chunk_index': chunk.chunk_index,
                'page_number': chunk.page_number
            }
            for chunk in chunks
        ]

        add_document_chunks(
            document_id=document_id,
            document_name=original_name,
            chunks=chunk_dicts
        )

        # Update document status in database
        result = await db.execute(
            select(Document).where(Document.id == uuid.UUID(document_id))
        )
        doc = result.scalar_one_or_none()

        if doc:
            doc.status = 'ready'
            doc.page_count = page_count
            doc.doc_metadata = {'chunk_count': len(chunks)}
            await db.commit()

    except Exception as e:
        # Update status to error
        result = await db.execute(
            select(Document).where(Document.id == uuid.UUID(document_id))
        )
        doc = result.scalar_one_or_none()

        if doc:
            doc.status = 'error'
            doc.doc_metadata = {'error': str(e)}
            await db.commit()


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """Upload and process a document."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    file_ext = get_file_extension(file.filename)
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Supported types: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Read file content
    content = await file.read()
    file_size = len(content)

    # Save file
    saved_filename = await save_uploaded_file(content, file.filename)

    # Create document record
    document = Document(
        filename=saved_filename,
        original_name=file.filename,
        file_type=file_ext,
        file_size=file_size,
        status='processing'
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    # Start background processing
    background_tasks.add_task(
        process_document_background,
        str(document.id),
        saved_filename,
        file.filename,
        file_ext,
        db
    )

    return document


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(db: AsyncSession = Depends(get_db)):
    """List all documents."""
    result = await db.execute(
        select(Document).order_by(Document.upload_date.desc())
    )
    documents = result.scalars().all()
    return documents


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Get a specific document."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return document


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Check document processing status."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    message = None
    if document.status == 'error' and document.doc_metadata:
        message = document.doc_metadata.get('error', 'Unknown error')
    elif document.status == 'ready':
        message = f"Document processed successfully. {document.doc_metadata.get('chunk_count', 0)} chunks created."

    return DocumentStatusResponse(
        id=document.id,
        status=document.status,
        message=message
    )


@router.delete("/{document_id}")
async def delete_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Delete a document."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from ChromaDB
    delete_document_chunks(str(document_id))

    # Delete file from disk
    delete_file(document.filename)

    # Delete from database
    await db.execute(delete(Document).where(Document.id == document_id))
    await db.commit()

    return {"message": "Document deleted successfully"}
