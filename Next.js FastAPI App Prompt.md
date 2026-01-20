# Document Q&A Application

Build a full-stack document Q&A application similar to Google's NotebookLM with the following architecture and features.

## Tech Stack

- **Frontend**: Next.js 14+ (App Router, TypeScript, Tailwind CSS)
- **Backend**: FastAPI (Python 3.11+)
- **Database**: Neon (PostgreSQL)
- **Vector Store**: ChromaDB (for document embeddings and semantic search)
- **LLM**: OpenAI API (GPT-4o) for chat and summarization

## Project Structure

```
project-root/
├── frontend/                 # Next.js application
│   ├── app/
│   │   ├── page.tsx         # Main application page
│   │   ├── layout.tsx
│   │   └── globals.css
│   ├── components/
│   │   ├── SourcePanel.tsx  # Left panel - document upload/management
│   │   ├── ChatPanel.tsx    # Center panel - chat interface
│   │   ├── StudioPanel.tsx  # Right panel - action tags
│   │   ├── DocumentUploader.tsx
│   │   ├── ChatMessage.tsx
│   │   └── ActionCard.tsx
│   ├── lib/
│   │   └── api.ts           # API client functions
│   └── types/
│       └── index.ts         # TypeScript interfaces
├── backend/
│   ├── main.py              # FastAPI application entry
│   ├── routers/
│   │   ├── documents.py     # Document upload/management endpoints
│   │   ├── chat.py          # Chat/Q&A endpoints
│   │   └── actions.py       # Action endpoints (summarize, etc.)
│   ├── services/
│   │   ├── document_processor.py  # PDF/text extraction and chunking
│   │   ├── embedding_service.py   # ChromaDB operations
│   │   ├── llm_service.py         # Claude API integration
│   │   └── summarizer.py          # Document summarization
│   ├── models/
│   │   └── schemas.py       # Pydantic models
│   ├── db/
│   │   └── database.py      # Neon PostgreSQL connection
│   └── requirements.txt
├── docker-compose.yml       # For local ChromaDB
└── .env.example
```

## Database Schema (Neon PostgreSQL)

```sql
-- Documents table
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename VARCHAR(255) NOT NULL,
    original_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_size INTEGER NOT NULL,
    page_count INTEGER,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'processing', -- processing, ready, error
    metadata JSONB
);

-- Chat sessions table
CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    title VARCHAR(255)
);

-- Link documents to sessions
CREATE TABLE session_documents (
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    PRIMARY KEY (session_id, document_id)
);

-- Chat messages table
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL, -- 'user' or 'assistant'
    content TEXT NOT NULL,
    sources JSONB, -- Array of source references
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Generated summaries table
CREATE TABLE summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    summary_type VARCHAR(50) NOT NULL, -- 'full', 'section', etc.
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Backend Implementation Details

### 1. Document Processing (`services/document_processor.py`)

```python
# Implement document processing with these features:
# - Support PDF, TXT, DOCX, MD files
# - Use PyPDF2 or pdfplumber for PDF extraction
# - Implement intelligent chunking:
#   - Chunk size: 1000 tokens with 200 token overlap
#   - Preserve paragraph boundaries where possible
#   - Handle large documents (100+ pages) efficiently
# - Extract metadata: page numbers, section headers
# - Process documents asynchronously using background tasks
```

### 2. ChromaDB Integration (`services/embedding_service.py`)

```python
# ChromaDB setup and operations:
# - Create a collection per document or use metadata filtering
# - Use sentence-transformers for embeddings (all-MiniLM-L6-v2)
# - Store chunk metadata: document_id, page_number, chunk_index
# - Implement semantic search with configurable top_k
# - Support filtering by document_id for multi-document sessions
```

### 3. Chat/RAG Implementation (`services/llm_service.py`)

```python
# RAG-based chat implementation:
# - Query ChromaDB for relevant chunks (top 5-10)
# - Build context from retrieved chunks
# - Use OpenAI API (GPT-4o) with structured prompts
# - Include source attribution in responses
# - Handle conversation history for context
# - Implement streaming responses using OpenAI's streaming API
```

### 4. Summarization (`services/summarizer.py`)

```python
# Document summarization:
# - For large documents, use hierarchical summarization:
#   1. Summarize each section/chunk
#   2. Combine section summaries
#   3. Generate final comprehensive summary
# - Support different summary lengths (brief, detailed)
# - Return structured summary with key points
# - Save summaries to database for reuse
```

### 5. API Endpoints

```python
# Documents Router (/api/documents)
POST   /upload          # Upload and process document
GET    /                # List all documents
GET    /{id}            # Get document details
DELETE /{id}            # Delete document
GET    /{id}/status     # Check processing status

# Chat Router (/api/chat)
POST   /sessions        # Create new chat session
GET    /sessions/{id}   # Get session with messages
POST   /sessions/{id}/messages  # Send message (with streaming)
POST   /sessions/{id}/documents # Add document to session

# Actions Router (/api/actions)
POST   /summarize       # Summarize document(s)
GET    /summaries/{document_id}  # Get existing summaries
```

## Frontend Implementation Details

### 1. Main Layout (`app/page.tsx`)

```tsx
// Three-panel layout:
// - Left panel (25% width): Source management
// - Center panel (50% width): Chat interface  
// - Right panel (25% width): Action studio
// Use CSS Grid or Flexbox for responsive layout
// Implement panel resizing (optional)
```

### 2. Source Panel (`components/SourcePanel.tsx`)

```tsx
// Features:
// - Drag-and-drop file upload zone
// - File type validation (PDF, TXT, DOCX, MD)
// - Upload progress indicator
// - List of uploaded documents with:
//   - Document name (truncated if long)
//   - Processing status indicator
//   - Checkbox for selecting documents for chat
//   - Delete button
// - "Select all sources" toggle
// - Document count indicator
```

### 3. Chat Panel (`components/ChatPanel.tsx`)

```tsx
// Features:
// - Chat header with document context
// - Scrollable message list
// - User and assistant message bubbles
// - Source citations in assistant messages (clickable)
// - Suggested follow-up questions
// - Message input with:
//   - Textarea (auto-expanding)
//   - Send button
//   - Selected source count indicator
// - Loading state with streaming text
// - Empty state with suggested prompts
```

### 4. Studio Panel (`components/StudioPanel.tsx`)

```tsx
// Action cards grid:
// - Summarizer card (primary action for now)
//   - Icon, title, description
//   - Click to trigger summarization
//   - Loading state while processing
//   - Display generated summary in modal or new panel
// - Placeholder cards for future actions:
//   - Mind Map (disabled)
//   - Flashcards (disabled)
//   - Quiz (disabled)
//   - Reports (disabled)
// - Recent actions/generations list
```

### 5. API Client (`lib/api.ts`)

```typescript
// Implement API functions:
// - uploadDocument(file: File): Promise<Document>
// - getDocuments(): Promise<Document[]>
// - deleteDocument(id: string): Promise<void>
// - createChatSession(): Promise<Session>
// - sendMessage(sessionId: string, message: string, documentIds: string[]): AsyncGenerator<string>
// - summarizeDocuments(documentIds: string[]): Promise<Summary>
// Use fetch with proper error handling
// Implement streaming for chat responses using ReadableStream
```

## Environment Variables

```env
# Backend (.env)
DATABASE_URL=postgresql://user:password@your-neon-host.neon.tech/dbname?sslmode=require
OPENAI_API_KEY=your-openai-api-key
CHROMA_HOST=localhost
CHROMA_PORT=8000
ALLOWED_ORIGINS=http://localhost:3000

# Frontend (.env.local)
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

## Key Implementation Notes

### Handling Large Documents

1. **Chunking Strategy**: 
   - Use RecursiveCharacterTextSplitter with 1000 char chunks, 200 overlap
   - Process chunks in batches of 100 for memory efficiency
   - Store chunk count in document metadata

2. **Async Processing**:
   - Use FastAPI BackgroundTasks for document processing
   - Implement WebSocket or polling for status updates
   - Show processing progress in UI

3. **Efficient Retrieval**:
   - Use ChromaDB's built-in pagination
   - Implement document-level caching for repeated queries
   - Consider hybrid search (keyword + semantic) for better results

### Streaming Chat Responses

```python
# Backend: Use StreamingResponse with OpenAI's streaming API
from openai import OpenAI

async def generate_response():
    client = OpenAI()
    stream = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": query_with_context}],
        stream=True
    )
    for chunk in stream:
        if chunk.choices[0].delta.content:
            yield f"data: {json.dumps({'content': chunk.choices[0].delta.content})}\n\n"

return StreamingResponse(generate_response(), media_type="text/event-stream")
```

```typescript
// Frontend: Use EventSource or fetch with ReadableStream
const response = await fetch(url, { method: 'POST', body: JSON.stringify(data) });
const reader = response.body?.getReader();
while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    // Process streamed chunk
}
```

### Error Handling

- Implement proper error boundaries in Next.js
- Return structured error responses from FastAPI
- Handle file upload failures gracefully
- Implement retry logic for LLM API calls
- Show user-friendly error messages

## Styling Guidelines

- Use Tailwind CSS for all styling
- Follow a clean, minimal design similar to the reference image
- Color scheme: Light background, subtle borders, accent colors for actions
- Implement loading skeletons for better UX
- Use icons from Lucide React or similar
- Ensure responsive design (collapse panels on mobile)

## Getting Started Commands

```bash
# Backend setup
cd backend
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
uvicorn main:app --reload

# Frontend setup
cd frontend
npm install
npm run dev

# ChromaDB (Docker)
docker run -p 8000:8000 chromadb/chroma
```

## Required Python Packages (requirements.txt)

```
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
python-multipart>=0.0.6
pydantic>=2.5.0
openai>=1.0.0
chromadb>=0.4.0
sentence-transformers>=2.2.0
pypdf2>=3.0.0
python-docx>=1.0.0
psycopg2-binary>=2.9.0
asyncpg>=0.29.0
sqlalchemy>=2.0.0
python-dotenv>=1.0.0
```

## Required NPM Packages

```json
{
  "dependencies": {
    "next": "14.x",
    "react": "18.x",
    "react-dom": "18.x",
    "tailwindcss": "3.x",
    "lucide-react": "latest",
    "react-dropzone": "latest",
    "uuid": "latest"
  },
  "devDependencies": {
    "typescript": "5.x",
    "@types/react": "18.x",
    "@types/node": "20.x"
  }
}
```

## Acceptance Criteria

1. ✅ User can upload PDF/TXT/DOCX documents via drag-and-drop or file picker
2. ✅ Documents are processed and indexed in ChromaDB
3. ✅ User can see upload progress and processing status
4. ✅ User can select which documents to include in chat context
5. ✅ User can ask questions and receive relevant answers with source citations
6. ✅ Chat responses stream in real-time
7. ✅ User can click "Summarizer" action to generate document summary
8. ✅ Summary is displayed and saved for future reference
9. ✅ Large documents (100+ pages) are handled without timeout or memory issues
10. ✅ All data persists in Neon PostgreSQL database

Build this application step by step, starting with the backend infrastructure, then the frontend, ensuring each component works before moving to the next.
