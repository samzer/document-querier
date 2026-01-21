import os
import io
import json
import asyncio
from typing import List, AsyncGenerator, Union
from openai import OpenAI, AsyncOpenAI
from dotenv import load_dotenv
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_JUSTIFY

from services.embedding_service import get_document_chunks

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

client = OpenAI(api_key=OPENAI_API_KEY)
async_client = AsyncOpenAI(api_key=OPENAI_API_KEY)


SUMMARY_PROMPTS = {
    "brief": """Create a brief summary of the following document content in 2-3 paragraphs.
Focus on the main topic and key takeaways.

Document Content:
{content}

Provide a concise summary:""",

    "full": """Create a comprehensive summary of the following document content.
Include:
1. Main topic and purpose
2. Key points and arguments
3. Important details and findings
4. Conclusions

Document Content:
{content}

Provide a detailed summary:""",

    "detailed": """Create an in-depth analysis and summary of the following document content.
Structure your response as:

## Overview
Brief description of what the document covers

## Key Points
- List the main points with explanations

## Important Details
Elaborate on significant information

## Conclusions
Summary of findings and takeaways

Document Content:
{content}

Provide your analysis:"""
}


def summarize_chunk_sync(text: str, summary_type: str = "brief", use_fast_model: bool = False) -> str:
    """Summarize a single chunk of text (synchronous)."""
    prompt = SUMMARY_PROMPTS.get(summary_type, SUMMARY_PROMPTS["brief"])
    model = "gpt-4o-mini" if use_fast_model else "gpt-4o"

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You are an expert at summarizing documents. "
                          "Create clear, accurate summaries that capture the essential information."
            },
            {
                "role": "user",
                "content": prompt.format(content=text)
            }
        ],
        temperature=0.5,
        max_tokens=1000
    )

    return response.choices[0].message.content or ""


async def summarize_chunk_async(text: str, summary_type: str = "brief", use_fast_model: bool = False, multi_doc: bool = False) -> str:
    """Summarize a single chunk of text (async - non-blocking)."""
    prompt = SUMMARY_PROMPTS.get(summary_type, SUMMARY_PROMPTS["brief"])
    model = "gpt-4o-mini" if use_fast_model else "gpt-4o"

    if multi_doc:
        system_content = (
            "You are an expert at summarizing content from multiple documents. "
            "The content includes labels like [From: document name] to indicate the source. "
            "Create clear, accurate summaries that capture the essential information from ALL documents."
        )
    else:
        system_content = (
            "You are an expert at summarizing documents. "
            "Create clear, accurate summaries that capture the essential information."
        )

    response = await async_client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": system_content
            },
            {
                "role": "user",
                "content": prompt.format(content=text)
            }
        ],
        temperature=0.5,
        max_tokens=1000
    )

    return response.choices[0].message.content or ""


async def summarize_with_progress(
    document_ids: Union[List[str], str],
    document_names: dict = None,
    display_name: str = "Document",
    summary_type: str = "full"
) -> AsyncGenerator[str, None]:
    """
    Summarize one or more documents with progress updates.

    Yields JSON strings with progress updates and final result.
    """
    # Normalize to list
    if isinstance(document_ids, str):
        document_ids = [document_ids]

    if document_names is None:
        document_names = {}

    # Get chunks for each document, with fair distribution
    num_docs = len(document_ids)
    max_total_chunks = 100
    chunks_per_doc = max(10, max_total_chunks // num_docs)  # At least 10 chunks per doc

    all_chunks = []
    for doc_id in document_ids:
        chunks = get_document_chunks(doc_id, limit=chunks_per_doc)
        doc_name = document_names.get(doc_id, f"Document {doc_id[:8]}")
        # Add document name to each chunk's metadata
        for chunk in chunks:
            chunk['doc_label'] = doc_name
        all_chunks.extend(chunks)
        print(f"[Summarizer] Got {len(chunks)} chunks from document: {doc_name}")

    if not all_chunks:
        yield json.dumps({"type": "error", "message": "No content found for the selected documents."})
        return

    total_chunks = len(all_chunks)
    chunks = all_chunks  # Use all collected chunks (already limited per document)

    yield json.dumps({
        "type": "progress",
        "stage": "Starting",
        "message": f"Processing {total_chunks} chunks from {num_docs} document(s)...",
        "progress": 5
    })
    await asyncio.sleep(0.1)

    # For small documents, summarize directly
    if len(chunks) <= 10:
        yield json.dumps({
            "type": "progress",
            "stage": "Summarizing",
            "message": "Generating summary...",
            "progress": 50
        })
        # Small delay to ensure the progress event is sent before blocking
        await asyncio.sleep(0.1)

        # Include document labels if multiple documents
        if num_docs > 1:
            combined_text = "\n\n".join([
                f"[From: {chunk.get('doc_label', 'Unknown')}]\n{chunk['text']}"
                for chunk in chunks
            ])
        else:
            combined_text = "\n\n".join([chunk['text'] for chunk in chunks])

        summary = await summarize_chunk_async(combined_text, summary_type, multi_doc=(num_docs > 1))

        yield json.dumps({
            "type": "progress",
            "stage": "Generating PDF",
            "message": "Creating PDF document...",
            "progress": 90
        })
        await asyncio.sleep(0.1)

        # Generate PDF
        pdf_base64 = generate_summary_pdf(summary, display_name, summary_type)

        yield json.dumps({
            "type": "complete",
            "summary": summary,
            "pdf": pdf_base64,
            "progress": 100
        })
        return

    # For larger documents, use hierarchical approach
    chunk_size = 20
    total_groups = (len(chunks) + chunk_size - 1) // chunk_size
    intermediate_summaries = []

    doc_word = "documents" if num_docs > 1 else "document"
    yield json.dumps({
        "type": "progress",
        "stage": "Analyzing",
        "message": f"Analyzing {doc_word} in {total_groups} sections...",
        "progress": 10
    })
    await asyncio.sleep(0.1)

    for i in range(0, len(chunks), chunk_size):
        group = chunks[i:i + chunk_size]
        # Include document labels if multiple documents
        if num_docs > 1:
            group_text = "\n\n".join([
                f"[From: {chunk.get('doc_label', 'Unknown')}]\n{chunk['text']}"
                for chunk in group
            ])
        else:
            group_text = "\n\n".join([chunk['text'] for chunk in group])

        group_num = i // chunk_size + 1
        progress = 10 + int((group_num / total_groups) * 60)

        yield json.dumps({
            "type": "progress",
            "stage": "Analyzing",
            "message": f"Processing section {group_num} of {total_groups}...",
            "progress": progress
        })
        # Small delay to ensure the progress event is sent
        await asyncio.sleep(0.1)

        summary = await summarize_chunk_async(group_text, "brief", use_fast_model=True, multi_doc=(num_docs > 1))
        intermediate_summaries.append(summary)

    yield json.dumps({
        "type": "progress",
        "stage": "Combining",
        "message": "Combining section summaries...",
        "progress": 75
    })
    await asyncio.sleep(0.1)

    # Combine intermediate summaries
    if len(intermediate_summaries) > 5:
        combined_summaries = "\n\n---\n\n".join(intermediate_summaries)
        final_input = await summarize_chunk_async(combined_summaries, "brief", use_fast_model=True)
    else:
        final_input = "\n\n---\n\n".join(intermediate_summaries)

    yield json.dumps({
        "type": "progress",
        "stage": "Finalizing",
        "message": "Generating final summary...",
        "progress": 85
    })
    await asyncio.sleep(0.1)

    # Generate final summary
    if num_docs > 1:
        final_prompt = f"""Based on the following section summaries from {num_docs} different documents, create a {summary_type} combined summary.

Section Summaries:
{final_input}

Create a cohesive summary that integrates all the key information from ALL documents. Make sure to cover the main points from each document."""
        system_content = "You are an expert at creating comprehensive summaries of multiple documents. Synthesize information from different sources into a cohesive narrative that covers all documents."
    else:
        final_prompt = f"""Based on the following section summaries, create a {summary_type} summary of the entire document.

Section Summaries:
{final_input}

Create a cohesive summary that integrates all the key information:"""
        system_content = "You are an expert at creating comprehensive document summaries. Synthesize information from multiple sections into a cohesive narrative."

    response = await async_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": system_content
            },
            {
                "role": "user",
                "content": final_prompt
            }
        ],
        temperature=0.5,
        max_tokens=2000
    )

    summary = response.choices[0].message.content or ""

    yield json.dumps({
        "type": "progress",
        "stage": "Generating PDF",
        "message": "Creating PDF document...",
        "progress": 95
    })
    await asyncio.sleep(0.1)

    # Generate PDF
    pdf_base64 = generate_summary_pdf(summary, display_name, summary_type)

    yield json.dumps({
        "type": "complete",
        "summary": summary,
        "pdf": pdf_base64,
        "progress": 100
    })


def generate_summary_pdf(summary: str, document_name: str, summary_type: str) -> str:
    """Generate a PDF from the summary and return as base64 string."""
    import base64

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=30
    )

    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor='gray',
        spaceAfter=20
    )

    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=11,
        leading=16,
        alignment=TA_JUSTIFY,
        spaceAfter=12
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        spaceBefore=20,
        spaceAfter=10
    )

    story = []

    # Title
    story.append(Paragraph(f"Document Summary", title_style))
    story.append(Paragraph(f"Source: {document_name}", subtitle_style))
    story.append(Paragraph(f"Summary Type: {summary_type.capitalize()}", subtitle_style))
    story.append(Spacer(1, 0.3 * inch))

    # Process summary content
    # Split by markdown headers if present
    lines = summary.split('\n')
    current_paragraph = []

    for line in lines:
        line = line.strip()
        if not line:
            if current_paragraph:
                text = ' '.join(current_paragraph)
                # Escape special characters for reportlab
                text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                story.append(Paragraph(text, body_style))
                current_paragraph = []
        elif line.startswith('## '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                story.append(Paragraph(text, body_style))
                current_paragraph = []
            heading = line[3:].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            story.append(Paragraph(heading, heading_style))
        elif line.startswith('# '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                story.append(Paragraph(text, body_style))
                current_paragraph = []
            heading = line[2:].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            story.append(Paragraph(heading, title_style))
        elif line.startswith('- '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                story.append(Paragraph(text, body_style))
                current_paragraph = []
            bullet_text = line[2:].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            story.append(Paragraph(f"• {bullet_text}", body_style))
        else:
            current_paragraph.append(line)

    # Don't forget the last paragraph
    if current_paragraph:
        text = ' '.join(current_paragraph)
        text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        story.append(Paragraph(text, body_style))

    doc.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return base64.b64encode(pdf_bytes).decode('utf-8')


# Keep the old functions for backward compatibility
async def summarize_chunk(text: str, summary_type: str = "brief", use_fast_model: bool = False) -> str:
    """Summarize a single chunk of text."""
    return summarize_chunk_sync(text, summary_type, use_fast_model)


async def hierarchical_summarize(chunks: List[dict], summary_type: str = "full") -> str:
    """Perform hierarchical summarization for large documents."""
    if len(chunks) <= 10:
        combined_text = "\n\n".join([chunk['text'] for chunk in chunks])
        return await summarize_chunk(combined_text, summary_type)

    max_chunks = min(len(chunks), 100)
    chunks = chunks[:max_chunks]
    chunk_size = 20
    intermediate_summaries = []

    for i in range(0, len(chunks), chunk_size):
        group = chunks[i:i + chunk_size]
        group_text = "\n\n".join([chunk['text'] for chunk in group])
        summary = await summarize_chunk(group_text, "brief", use_fast_model=True)
        intermediate_summaries.append(summary)

    if len(intermediate_summaries) > 5:
        combined_summaries = "\n\n---\n\n".join(intermediate_summaries)
        mid_level = await summarize_chunk(combined_summaries, "brief", use_fast_model=True)
        final_input = mid_level
    else:
        final_input = "\n\n---\n\n".join(intermediate_summaries)

    final_prompt = f"""Based on the following section summaries, create a {summary_type} summary of the entire document.

Section Summaries:
{final_input}

Create a cohesive summary that integrates all the key information:"""

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": "You are an expert at creating comprehensive document summaries. "
                          "Synthesize information from multiple sections into a cohesive narrative."
            },
            {
                "role": "user",
                "content": final_prompt
            }
        ],
        temperature=0.5,
        max_tokens=2000
    )

    return response.choices[0].message.content or ""


async def summarize_document(document_id: str, summary_type: str = "full") -> str:
    """Summarize a document by its ID."""
    chunks = get_document_chunks(document_id, limit=500)

    if not chunks:
        return "No content found for this document."

    summary = await hierarchical_summarize(chunks, summary_type)
    return summary


async def summarize_multiple_documents(
    document_ids: List[str],
    summary_type: str = "full"
) -> str:
    """Summarize multiple documents together."""
    all_chunks = []

    for doc_id in document_ids:
        chunks = get_document_chunks(doc_id, limit=200)
        if chunks:
            chunks[0]['text'] = f"[Document: {doc_id}]\n" + chunks[0]['text']
        all_chunks.extend(chunks)

    if not all_chunks:
        return "No content found in the selected documents."

    summary = await hierarchical_summarize(all_chunks, summary_type)
    return summary
