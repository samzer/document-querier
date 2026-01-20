import os
import uuid
import aiofiles
from typing import List, Tuple, Optional
from PyPDF2 import PdfReader
from docx import Document as DocxDocument
import markdown


UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Chunking parameters
CHUNK_SIZE = 1000  # characters
CHUNK_OVERLAP = 200


class DocumentChunk:
    def __init__(
        self,
        text: str,
        chunk_index: int,
        page_number: Optional[int] = None,
        metadata: Optional[dict] = None
    ):
        self.text = text
        self.chunk_index = chunk_index
        self.page_number = page_number
        self.metadata = metadata or {}


async def save_uploaded_file(file_content: bytes, filename: str) -> str:
    """Save uploaded file to disk and return the saved filename."""
    unique_filename = f"{uuid.uuid4()}_{filename}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)

    async with aiofiles.open(file_path, 'wb') as f:
        await f.write(file_content)

    return unique_filename


def extract_text_from_pdf(file_path: str) -> Tuple[str, int]:
    """Extract text from PDF file. Returns (text, page_count)."""
    reader = PdfReader(file_path)
    pages = []

    for page_num, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        pages.append((page_num + 1, text))

    full_text = "\n\n".join([f"[Page {num}]\n{text}" for num, text in pages])
    return full_text, len(reader.pages)


def extract_text_from_docx(file_path: str) -> Tuple[str, int]:
    """Extract text from DOCX file. Returns (text, estimated_page_count)."""
    doc = DocxDocument(file_path)
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    full_text = "\n\n".join(paragraphs)

    # Estimate page count (rough approximation: ~3000 chars per page)
    estimated_pages = max(1, len(full_text) // 3000)
    return full_text, estimated_pages


def extract_text_from_txt(file_path: str) -> Tuple[str, int]:
    """Extract text from TXT file. Returns (text, estimated_page_count)."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        text = f.read()

    estimated_pages = max(1, len(text) // 3000)
    return text, estimated_pages


def extract_text_from_md(file_path: str) -> Tuple[str, int]:
    """Extract text from Markdown file. Returns (text, estimated_page_count)."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        md_content = f.read()

    # Convert markdown to plain text (strip HTML tags)
    html = markdown.markdown(md_content)
    # Simple HTML tag removal
    import re
    text = re.sub('<[^<]+?>', '', html)

    estimated_pages = max(1, len(text) // 3000)
    return text, estimated_pages


def extract_text(file_path: str, file_type: str) -> Tuple[str, int]:
    """Extract text from file based on type. Returns (text, page_count)."""
    full_path = os.path.join(UPLOAD_DIR, file_path)

    extractors = {
        'pdf': extract_text_from_pdf,
        'docx': extract_text_from_docx,
        'txt': extract_text_from_txt,
        'md': extract_text_from_md,
    }

    extractor = extractors.get(file_type.lower())
    if not extractor:
        raise ValueError(f"Unsupported file type: {file_type}")

    return extractor(full_path)


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[DocumentChunk]:
    """
    Split text into overlapping chunks while trying to preserve paragraph boundaries.
    """
    chunks = []

    # Split by paragraphs first
    paragraphs = text.split('\n\n')

    current_chunk = ""
    current_page = 1
    chunk_start_page = 1  # Track the page when chunk started
    chunk_index = 0

    for para in paragraphs:
        # Check for page markers
        if para.startswith('[Page '):
            try:
                page_str = para.split(']')[0].replace('[Page ', '')
                new_page = int(page_str)

                # If we have content and page is changing, save current chunk first
                if current_chunk.strip() and new_page != current_page:
                    chunks.append(DocumentChunk(
                        text=current_chunk.strip(),
                        chunk_index=chunk_index,
                        page_number=chunk_start_page
                    ))
                    chunk_index += 1

                    # Keep overlap from the end of current chunk
                    if overlap > 0:
                        current_chunk = current_chunk[-overlap:]
                    else:
                        current_chunk = ""
                    chunk_start_page = new_page

                current_page = new_page
                para = ']'.join(para.split(']')[1:]).strip()
                if not para:
                    continue
            except (ValueError, IndexError):
                pass

        # If adding this paragraph exceeds chunk size, save current chunk and start new one
        if len(current_chunk) + len(para) > chunk_size and current_chunk:
            chunks.append(DocumentChunk(
                text=current_chunk.strip(),
                chunk_index=chunk_index,
                page_number=chunk_start_page
            ))
            chunk_index += 1

            # Keep overlap from the end of current chunk
            if overlap > 0:
                current_chunk = current_chunk[-overlap:] + "\n\n" + para
            else:
                current_chunk = para
            chunk_start_page = current_page  # New chunk starts on current page
        else:
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para
                chunk_start_page = current_page  # Track when this chunk started

    # Don't forget the last chunk
    if current_chunk.strip():
        chunks.append(DocumentChunk(
            text=current_chunk.strip(),
            chunk_index=chunk_index,
            page_number=chunk_start_page
        ))

    return chunks


async def process_document(filename: str, file_type: str) -> Tuple[List[DocumentChunk], int]:
    """
    Process a document: extract text, chunk it, and return chunks with page count.
    """
    text, page_count = extract_text(filename, file_type)
    chunks = chunk_text(text)

    return chunks, page_count


def delete_file(filename: str) -> bool:
    """Delete a file from the uploads directory."""
    file_path = os.path.join(UPLOAD_DIR, filename)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False
    except Exception:
        return False
