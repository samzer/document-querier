# Document Querier

A powerful document Q&A application inspired by Google NotebookLM. Upload documents, ask questions, and get AI-powered answers with source citations.

## Features

- **Document Management**: Upload and organize PDF, DOCX, TXT, and Markdown files into projects
- **AI-Powered Chat**: Ask questions about your documents and get accurate answers with source citations
- **Multi-Document Context**: Select multiple documents to query across all of them simultaneously
- **Document Summarization**: Generate comprehensive summaries with PDF export
- **Streaming Responses**: Real-time streaming for chat and summarization progress
- **Chat History**: Access previous conversations within each project
- **Source Citations**: Every answer includes references to specific documents and page numbers

## Tech Stack

### Frontend
- **Next.js 14** (App Router) with TypeScript
- **React 18** with Tailwind CSS
- **Lucide React** for icons
- **React Dropzone** for file uploads

### Backend
- **FastAPI** (Python 3.11+)
- **SQLAlchemy 2.0** with async support
- **Pydantic** for data validation

### Databases & AI
- **PostgreSQL** (Neon serverless) - Primary database
- **ChromaDB** - Vector store for semantic search
- **OpenAI GPT-4o** - Chat and summarization
- **Sentence Transformers** - Document embeddings

## Prerequisites

- Python 3.11+
- Node.js 18+
- Docker (for ChromaDB)
- OpenAI API key
- Neon PostgreSQL database (or any PostgreSQL instance)

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd document-querier
```

### 2. Set up the Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file and configure
cp .env.example .env
```

Edit `.env` with your credentials:
```env
DATABASE_URL=postgresql://user:password@host/database?sslmode=require
OPENAI_API_KEY=sk-your-openai-api-key
CHROMA_HOST=localhost
CHROMA_PORT=8000
ALLOWED_ORIGINS=http://localhost:3000
```

### 3. Set up the Frontend

```bash
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .env.local.example .env.local
```

Edit `.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

### 4. Start ChromaDB

```bash
# From project root
docker-compose up -d
```

## Running the Application

### Start the Backend

```bash
cd backend
source venv/bin/activate
uvicorn main:app --reload --port 8000
```

### Start the Frontend

```bash
cd frontend
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Project Structure

```
document-querier/
├── backend/
│   ├── main.py                 # FastAPI application entry
│   ├── requirements.txt        # Python dependencies
│   ├── db/
│   │   └── database.py         # Database connection setup
│   ├── models/
│   │   ├── db_models.py        # SQLAlchemy ORM models
│   │   └── schemas.py          # Pydantic schemas
│   ├── routers/
│   │   ├── documents.py        # Document endpoints
│   │   ├── chat.py             # Chat endpoints
│   │   ├── actions.py          # Summarization endpoints
│   │   └── projects.py         # Project endpoints
│   ├── services/
│   │   ├── document_processor.py   # PDF/DOCX extraction
│   │   ├── embedding_service.py    # ChromaDB integration
│   │   ├── llm_service.py          # OpenAI integration
│   │   └── summarizer.py           # Document summarization
│   └── uploads/                # Uploaded files storage
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx            # Home page (projects list)
│   │   └── project/[id]/       # Project detail page
│   ├── components/
│   │   ├── SourcePanel.tsx     # Document management panel
│   │   ├── ChatPanel.tsx       # Chat interface
│   │   ├── StudioPanel.tsx     # Actions panel
│   │   └── ...
│   ├── lib/
│   │   └── api.ts              # API client
│   └── types/
│       └── index.ts            # TypeScript interfaces
│
└── docker-compose.yml          # ChromaDB container
```

## API Endpoints

### Projects
- `GET /api/projects/` - List all projects
- `POST /api/projects/` - Create a new project
- `GET /api/projects/{id}` - Get project with documents
- `DELETE /api/projects/{id}` - Delete a project

### Documents
- `POST /api/projects/{id}/documents` - Upload document to project
- `DELETE /api/projects/{id}/documents/{doc_id}` - Remove document
- `GET /api/documents/{id}/status` - Get processing status

### Chat
- `POST /api/chat/sessions` - Create chat session
- `GET /api/chat/sessions/{id}` - Get session with messages
- `POST /api/chat/sessions/{id}/messages` - Send message (streaming)
- `GET /api/chat/sessions/project/{id}` - Get project's chat history

### Actions
- `POST /api/actions/summarize/stream` - Generate summary (streaming)
- `GET /api/actions/summaries` - List recent summaries

## Usage

1. **Create a Project**: Click "New Project" on the home page
2. **Upload Documents**: Drag and drop files into the Sources panel
3. **Select Documents**: Check the documents you want to query
4. **Ask Questions**: Type your question in the chat input
5. **View Sources**: Click on source citations to see the referenced text
6. **Generate Summaries**: Use the Studio panel to create document summaries

## Supported File Types

- PDF (`.pdf`)
- Microsoft Word (`.docx`)
- Plain Text (`.txt`)
- Markdown (`.md`)

Maximum file size: 50MB

## Environment Variables

### Backend

| Variable | Description | Required |
|----------|-------------|----------|
| `DATABASE_URL` | PostgreSQL connection string | Yes |
| `OPENAI_API_KEY` | OpenAI API key | Yes |
| `CHROMA_HOST` | ChromaDB host | No (default: localhost) |
| `CHROMA_PORT` | ChromaDB port | No (default: 8000) |
| `ALLOWED_ORIGINS` | CORS allowed origins | No (default: http://localhost:3000) |

### Frontend

| Variable | Description | Required |
|----------|-------------|----------|
| `NEXT_PUBLIC_API_URL` | Backend API URL | Yes |

## Development

### Running Tests

#### Backend Tests

The backend uses pytest with pytest-asyncio for async test support.

```bash
cd backend

# Activate virtual environment
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install test dependencies (included in requirements.txt)
pip install -r requirements.txt

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_services.py

# Run with coverage report
pytest --cov=. --cov-report=html
```

**Test Structure:**
- `tests/test_services.py` - Unit tests for document processing, embeddings, LLM, and summarization services
- `tests/test_projects.py` - API tests for project endpoints
- `tests/test_documents.py` - API tests for document upload and management
- `tests/test_chat.py` - API tests for chat sessions and messages
- `tests/test_actions.py` - API tests for summarization actions

**Note:** Backend tests use an in-memory SQLite database and mock external services (OpenAI, ChromaDB), so no external dependencies are required to run them.

#### Frontend Tests

The frontend uses Jest with React Testing Library.

```bash
cd frontend

# Install dependencies
npm install

# Run all tests
npm test

# Run tests in watch mode
npm test -- --watch

# Run specific test file
npm test -- --testPathPattern=ChatPanel

# Run with coverage report
npm test -- --coverage
```

**Test Structure:**
- `__tests__/components/` - Component tests (ChatPanel, SourcePanel, StudioPanel)
- `__tests__/lib/` - API client and utility tests

### Database Migrations

The application uses SQLAlchemy's `create_all()` for table creation. For production, consider using Alembic for migrations.

## Deployment

### Backend
- Deploy to any Python-compatible platform (Railway, Render, AWS, etc.)
- Ensure environment variables are set
- ChromaDB can be self-hosted or use Chroma Cloud

### Frontend
- Deploy to Vercel (recommended for Next.js)
- Set `NEXT_PUBLIC_API_URL` to your backend URL

## License

MIT License

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request
