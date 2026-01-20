import {
  Document,
  DocumentStatus,
  ChatSession,
  Summary,
  StreamChunk,
  SourceReference,
  SummaryProgress,
  Project,
  ProjectWithDocuments,
} from '@/types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api';

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'An error occurred' }));
    throw new ApiError(response.status, error.detail || 'An error occurred');
  }
  return response.json();
}

// Document API
export async function uploadDocument(file: File): Promise<Document> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_URL}/documents/upload`, {
    method: 'POST',
    body: formData,
  });

  return handleResponse<Document>(response);
}

export async function getDocuments(): Promise<Document[]> {
  const response = await fetch(`${API_URL}/documents/`);
  return handleResponse<Document[]>(response);
}

export async function getDocument(id: string): Promise<Document> {
  const response = await fetch(`${API_URL}/documents/${id}`);
  return handleResponse<Document>(response);
}

export async function getDocumentStatus(id: string): Promise<DocumentStatus> {
  const response = await fetch(`${API_URL}/documents/${id}/status`);
  return handleResponse<DocumentStatus>(response);
}

export async function deleteDocument(id: string): Promise<void> {
  const response = await fetch(`${API_URL}/documents/${id}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to delete' }));
    throw new ApiError(response.status, error.detail);
  }
}

// Chat API
export async function createChatSession(
  title?: string,
  documentIds?: string[],
  projectId?: string
): Promise<ChatSession> {
  const response = await fetch(`${API_URL}/chat/sessions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, document_ids: documentIds, project_id: projectId }),
  });

  return handleResponse<ChatSession>(response);
}

export async function getChatSession(sessionId: string): Promise<ChatSession> {
  const response = await fetch(`${API_URL}/chat/sessions/${sessionId}`);
  return handleResponse<ChatSession>(response);
}

export async function getProjectSessions(projectId: string): Promise<ChatSession[]> {
  const response = await fetch(`${API_URL}/chat/sessions/project/${projectId}`);
  return handleResponse<ChatSession[]>(response);
}

export async function addDocumentsToSession(
  sessionId: string,
  documentIds: string[]
): Promise<void> {
  const response = await fetch(`${API_URL}/chat/sessions/${sessionId}/documents`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_ids: documentIds }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to add documents' }));
    throw new ApiError(response.status, error.detail);
  }
}

export async function* sendMessage(
  sessionId: string,
  content: string,
  documentIds: string[]
): AsyncGenerator<StreamChunk> {
  const response = await fetch(`${API_URL}/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, document_ids: documentIds }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to send message' }));
    throw new ApiError(response.status, error.detail);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('No response body');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6));
          yield data as StreamChunk;
        } catch {
          // Skip invalid JSON
        }
      }
    }
  }
}

// Actions API
export async function summarizeDocuments(
  documentIds: string[],
  summaryType: 'brief' | 'full' | 'detailed' = 'full'
): Promise<Summary> {
  const response = await fetch(`${API_URL}/actions/summarize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_ids: documentIds, summary_type: summaryType }),
  });

  return handleResponse<Summary>(response);
}

export async function* summarizeDocumentsWithProgress(
  documentIds: string[],
  summaryType: 'brief' | 'full' | 'detailed' = 'full'
): AsyncGenerator<SummaryProgress> {
  const response = await fetch(`${API_URL}/actions/summarize/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document_ids: documentIds, summary_type: summaryType }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to summarize' }));
    throw new ApiError(response.status, error.detail);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('No response body');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6));
          yield data as SummaryProgress;
        } catch {
          // Skip invalid JSON
        }
      }
    }
  }
}

export function downloadPdf(base64Data: string, filename: string): void {
  const byteCharacters = atob(base64Data);
  const byteNumbers = new Array(byteCharacters.length);
  for (let i = 0; i < byteCharacters.length; i++) {
    byteNumbers[i] = byteCharacters.charCodeAt(i);
  }
  const byteArray = new Uint8Array(byteNumbers);
  const blob = new Blob([byteArray], { type: 'application/pdf' });

  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export async function getDocumentSummaries(documentId: string): Promise<Summary[]> {
  const response = await fetch(`${API_URL}/actions/summaries/${documentId}`);
  return handleResponse<Summary[]>(response);
}

export async function getAllSummaries(limit: number = 20): Promise<Summary[]> {
  const response = await fetch(`${API_URL}/actions/summaries?limit=${limit}`);
  return handleResponse<Summary[]>(response);
}

// Utility for polling document status
export async function pollDocumentStatus(
  documentId: string,
  onUpdate: (status: DocumentStatus) => void,
  interval: number = 2000,
  maxAttempts: number = 60
): Promise<DocumentStatus> {
  let attempts = 0;

  while (attempts < maxAttempts) {
    const status = await getDocumentStatus(documentId);
    onUpdate(status);

    if (status.status === 'ready' || status.status === 'error') {
      return status;
    }

    await new Promise((resolve) => setTimeout(resolve, interval));
    attempts++;
  }

  throw new Error('Document processing timed out');
}

// Project API
export async function createProject(name: string, description?: string): Promise<Project> {
  const response = await fetch(`${API_URL}/projects/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description }),
  });
  return handleResponse<Project>(response);
}

export async function getProjects(): Promise<Project[]> {
  const response = await fetch(`${API_URL}/projects/`);
  return handleResponse<Project[]>(response);
}

export async function getProject(projectId: string): Promise<ProjectWithDocuments> {
  const response = await fetch(`${API_URL}/projects/${projectId}`);
  return handleResponse<ProjectWithDocuments>(response);
}

export async function updateProject(
  projectId: string,
  data: { name?: string; description?: string }
): Promise<Project> {
  const response = await fetch(`${API_URL}/projects/${projectId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return handleResponse<Project>(response);
}

export async function deleteProject(projectId: string): Promise<void> {
  const response = await fetch(`${API_URL}/projects/${projectId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to delete' }));
    throw new ApiError(response.status, error.detail);
  }
}

export async function uploadDocumentToProject(projectId: string, file: File): Promise<Document> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_URL}/projects/${projectId}/documents`, {
    method: 'POST',
    body: formData,
  });

  return handleResponse<Document>(response);
}

export interface UploadProgress {
  phase: 'uploading' | 'processing' | 'complete' | 'error';
  uploadProgress: number; // 0-100
  fileName: string;
  error?: string;
}

export function uploadDocumentToProjectWithProgress(
  projectId: string,
  file: File,
  onProgress: (progress: UploadProgress) => void
): Promise<Document> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append('file', file);

    const xhr = new XMLHttpRequest();
    let uploadComplete = false;

    xhr.upload.addEventListener('progress', (event) => {
      if (event.lengthComputable) {
        const percentComplete = Math.round((event.loaded / event.total) * 100);
        onProgress({
          phase: 'uploading',
          uploadProgress: percentComplete,
          fileName: file.name,
        });
      }
    });

    xhr.upload.addEventListener('load', () => {
      // Upload finished, now waiting for server to process
      uploadComplete = true;
      onProgress({
        phase: 'processing',
        uploadProgress: 100,
        fileName: file.name,
      });
    });

    xhr.addEventListener('load', () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const doc = JSON.parse(xhr.responseText) as Document;
          // Server finished processing, mark as complete
          onProgress({
            phase: 'complete',
            uploadProgress: 100,
            fileName: file.name,
          });
          resolve(doc);
        } catch {
          const error = 'Failed to parse response';
          onProgress({ phase: 'error', uploadProgress: 100, fileName: file.name, error });
          reject(new Error(error));
        }
      } else {
        let error = 'Upload failed';
        try {
          const errorData = JSON.parse(xhr.responseText);
          error = errorData.detail || error;
        } catch {}
        onProgress({ phase: 'error', uploadProgress: 100, fileName: file.name, error });
        reject(new ApiError(xhr.status, error));
      }
    });

    xhr.addEventListener('error', () => {
      const error = 'Network error';
      onProgress({ phase: 'error', uploadProgress: 0, fileName: file.name, error });
      reject(new Error(error));
    });

    xhr.open('POST', `${API_URL}/projects/${projectId}/documents`);
    xhr.send(formData);
  });
}

export async function removeDocumentFromProject(projectId: string, documentId: string): Promise<void> {
  const response = await fetch(`${API_URL}/projects/${projectId}/documents/${documentId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Failed to remove document' }));
    throw new ApiError(response.status, error.detail);
  }
}
