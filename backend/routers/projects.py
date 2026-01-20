import uuid
import logging
from typing import List
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

logger = logging.getLogger(__name__)

from db.database import get_db
from models.db_models import Project, Document, project_documents
from models.schemas import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectWithDocuments,
    DocumentResponse,
)
from services.document_processor import process_document, save_uploaded_file
from services.embedding_service import add_document_chunks, delete_document_chunks

router = APIRouter(prefix="/api/projects", tags=["projects"])


def get_file_extension(filename: str) -> str:
    """Extract file extension from filename."""
    return filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''


@router.post("/", response_model=ProjectResponse)
async def create_project(
    project: ProjectCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new project."""
    new_project = Project(
        name=project.name,
        description=project.description
    )
    db.add(new_project)
    await db.commit()
    await db.refresh(new_project)

    return ProjectResponse(
        id=new_project.id,
        name=new_project.name,
        description=new_project.description,
        created_at=new_project.created_at,
        updated_at=new_project.updated_at,
        document_count=0
    )


@router.get("/", response_model=List[ProjectResponse])
async def list_projects(db: AsyncSession = Depends(get_db)):
    """List all projects with document counts."""
    # Query projects with document count
    result = await db.execute(
        select(
            Project,
            func.count(project_documents.c.document_id).label('doc_count')
        )
        .outerjoin(project_documents, Project.id == project_documents.c.project_id)
        .group_by(Project.id)
        .order_by(Project.updated_at.desc())
    )

    projects = []
    for row in result.all():
        project = row[0]
        doc_count = row[1]
        projects.append(ProjectResponse(
            id=project.id,
            name=project.name,
            description=project.description,
            created_at=project.created_at,
            updated_at=project.updated_at,
            document_count=doc_count
        ))

    return projects


@router.get("/{project_id}", response_model=ProjectWithDocuments)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a project with its documents."""
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.documents))
        .where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return ProjectWithDocuments(
        id=project.id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        updated_at=project.updated_at,
        document_count=len(project.documents),
        documents=[DocumentResponse(
            id=doc.id,
            filename=doc.filename,
            original_name=doc.original_name,
            file_type=doc.file_type,
            file_size=doc.file_size,
            page_count=doc.page_count,
            upload_date=doc.upload_date,
            status=doc.status,
            doc_metadata=doc.doc_metadata
        ) for doc in project.documents]
    )


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID,
    project_update: ProjectUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a project."""
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project_update.name is not None:
        project.name = project_update.name
    if project_update.description is not None:
        project.description = project_update.description

    await db.commit()
    await db.refresh(project)

    # Get document count
    count_result = await db.execute(
        select(func.count(project_documents.c.document_id))
        .where(project_documents.c.project_id == project_id)
    )
    doc_count = count_result.scalar() or 0

    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        updated_at=project.updated_at,
        document_count=doc_count
    )


@router.delete("/{project_id}")
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Delete a project and optionally its documents."""
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.documents))
        .where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Delete associated documents from ChromaDB
    for doc in project.documents:
        delete_document_chunks(str(doc.id))

    # Delete the project (cascade will handle documents association)
    await db.delete(project)
    await db.commit()

    return {"message": "Project deleted successfully"}


@router.post("/{project_id}/documents", response_model=DocumentResponse)
async def upload_document_to_project(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """Upload a document to a project."""
    # Verify project exists
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate file type using extension
    file_ext = get_file_extension(file.filename)
    allowed_extensions = {'pdf', 'txt', 'docx', 'md'}
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{file_ext}' not supported. Allowed types: {', '.join(allowed_extensions)}"
        )

    # Read file content
    content = await file.read()

    # Save file to disk
    saved_filename = await save_uploaded_file(content, file.filename)

    # Create document record
    doc = Document(
        filename=saved_filename,
        original_name=file.filename,
        file_type=file_ext,
        file_size=len(content),
        status='processing'
    )

    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Store doc info before any potential issues
    doc_id = doc.id
    doc_filename = doc.filename
    doc_original_name = doc.original_name
    doc_file_type = doc.file_type
    doc_file_size = doc.file_size
    doc_upload_date = doc.upload_date

    # Associate document with project using direct insert
    await db.execute(
        project_documents.insert().values(project_id=project_id, document_id=doc_id)
    )
    await db.commit()

    # Process document
    try:
        chunks, page_count = await process_document(saved_filename, file_ext)

        # Convert chunks to dict format
        chunk_dicts = [
            {
                'text': chunk.text,
                'chunk_index': chunk.chunk_index,
                'page_number': chunk.page_number
            }
            for chunk in chunks
        ]

        # Add chunks to vector store
        add_document_chunks(str(doc_id), doc_original_name, chunk_dicts)

        # Update document status
        doc_result = await db.execute(
            select(Document).where(Document.id == doc_id)
        )
        doc = doc_result.scalar_one()
        doc.page_count = page_count
        doc.status = 'ready'
        doc.doc_metadata = {'chunk_count': len(chunks)}
        await db.commit()

        return DocumentResponse(
            id=doc_id,
            filename=doc_filename,
            original_name=doc_original_name,
            file_type=doc_file_type,
            file_size=doc_file_size,
            page_count=page_count,
            upload_date=doc_upload_date,
            status='ready',
            doc_metadata={'chunk_count': len(chunks)}
        )

    except Exception as e:
        import traceback
        logger.error(f"Error processing document: {str(e)}")
        logger.error(traceback.format_exc())
        print(f"ERROR: {str(e)}")
        print(traceback.format_exc())

        # Update status to error
        try:
            doc_result = await db.execute(
                select(Document).where(Document.id == doc_id)
            )
            doc = doc_result.scalar_one_or_none()
            if doc:
                doc.status = 'error'
                await db.commit()
        except:
            pass
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{project_id}/documents/{document_id}")
async def remove_document_from_project(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Remove a document from a project."""
    # Get project with documents
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.documents))
        .where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Find and remove the document
    doc_result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    doc = doc_result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from ChromaDB
    delete_document_chunks(str(document_id))

    # Remove association and delete document
    if doc in project.documents:
        project.documents.remove(doc)

    await db.delete(doc)
    await db.commit()

    return {"message": "Document removed successfully"}
