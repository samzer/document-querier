'use client';

import { useState, useEffect, useCallback } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { v4 as uuidv4 } from 'uuid';
import { ArrowLeft } from 'lucide-react';
import { Document, ChatMessage, ChatSession, Summary, SourceReference, ProjectWithDocuments } from '@/types';
import SourcePanel from '@/components/SourcePanel';
import ChatPanel from '@/components/ChatPanel';
import StudioPanel from '@/components/StudioPanel';
import {
  getProject,
  uploadDocumentToProjectWithProgress,
  removeDocumentFromProject,
  createChatSession,
  getChatSession,
  getProjectSessions,
  sendMessage,
  getAllSummaries,
  UploadProgress,
} from '@/lib/api';

export default function ProjectPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  // Project state
  const [project, setProject] = useState<ProjectWithDocuments | null>(null);
  const [isLoadingProject, setIsLoadingProject] = useState(true);

  // Document state
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocuments, setSelectedDocuments] = useState<Set<string>>(new Set());
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<Map<string, UploadProgress>>(new Map());

  // Chat state
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [chatSessions, setChatSessions] = useState<ChatSession[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streamingMessage, setStreamingMessage] = useState<string | null>(null);
  const [streamingStatus, setStreamingStatus] = useState<'searching' | 'generating' | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingSession, setIsLoadingSession] = useState(false);

  // Studio state
  const [recentSummaries, setRecentSummaries] = useState<Summary[]>([]);

  // Load project data
  useEffect(() => {
    if (projectId) {
      loadProject();
      loadSummaries();
      loadChatSessions();
    }
  }, [projectId]);

  const loadProject = async () => {
    try {
      setIsLoadingProject(true);
      const data = await getProject(projectId);
      setProject(data);
      setDocuments(data.documents);
    } catch (error) {
      console.error('Failed to load project:', error);
      router.push('/');
    } finally {
      setIsLoadingProject(false);
    }
  };

  const loadSummaries = async () => {
    try {
      const summaries = await getAllSummaries(10);
      setRecentSummaries(summaries);
    } catch (error) {
      console.error('Failed to load summaries:', error);
    }
  };

  const loadChatSessions = async () => {
    try {
      const sessions = await getProjectSessions(projectId);
      setChatSessions(sessions);
    } catch (error) {
      console.error('Failed to load chat sessions:', error);
    }
  };

  const loadSession = async (sessionIdToLoad: string) => {
    // Set session ID immediately for UI feedback
    setSessionId(sessionIdToLoad);
    setMessages([]);
    setIsLoadingSession(true);

    try {
      const session = await getChatSession(sessionIdToLoad);
      setMessages(session.messages || []);
    } catch (error) {
      console.error('Failed to load session:', error);
    } finally {
      setIsLoadingSession(false);
    }
  };

  // Document handlers
  const handleUpload = async (files: File[]) => {
    setIsUploading(true);

    for (const file of files) {
      // Initialize progress tracking for this file
      setUploadProgress((prev) => {
        const next = new Map(prev);
        next.set(file.name, {
          phase: 'uploading',
          uploadProgress: 0,
          fileName: file.name,
        });
        return next;
      });

      try {
        const doc = await uploadDocumentToProjectWithProgress(
          projectId,
          file,
          (progress) => {
            setUploadProgress((prev) => {
              const next = new Map(prev);
              next.set(file.name, progress);
              return next;
            });

            // Remove from progress after complete, with a short delay to show success
            if (progress.phase === 'complete') {
              setTimeout(() => {
                setUploadProgress((p) => {
                  const n = new Map(p);
                  n.delete(file.name);
                  return n;
                });
              }, 1500);
            }
          }
        );

        // Add document to list (it's already processed by the backend)
        setDocuments((prev) => [doc, ...prev]);
      } catch (error) {
        console.error('Failed to upload file:', file.name, error);
        setUploadProgress((prev) => {
          const next = new Map(prev);
          next.set(file.name, {
            phase: 'error',
            uploadProgress: 0,
            fileName: file.name,
            error: error instanceof Error ? error.message : 'Upload failed',
          });
          return next;
        });
      }
    }

    setIsUploading(false);
  };

  const handleDelete = async (id: string) => {
    // Optimistic update - remove from UI immediately
    const deletedDoc = documents.find((d) => d.id === id);
    setDocuments((prev) => prev.filter((d) => d.id !== id));
    setSelectedDocuments((prev) => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });

    try {
      await removeDocumentFromProject(projectId, id);
    } catch (error) {
      // Restore document if API call fails
      console.error('Failed to delete document:', error);
      if (deletedDoc) {
        setDocuments((prev) => [...prev, deletedDoc]);
      }
    }
  };

  const handleSelectDocument = (id: string) => {
    setSelectedDocuments((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleSelectAll = () => {
    const readyDocs = documents.filter((d) => d.status === 'ready');
    if (selectedDocuments.size === readyDocs.length) {
      setSelectedDocuments(new Set());
    } else {
      setSelectedDocuments(new Set(readyDocs.map((d) => d.id)));
    }
  };

  // Get selected document IDs in the same order as they appear in the documents list
  const getOrderedSelectedDocIds = useCallback(() => {
    return documents
      .filter((d) => selectedDocuments.has(d.id))
      .map((d) => d.id);
  }, [documents, selectedDocuments]);

  // Chat handlers
  const handleSendMessage = useCallback(
    async (content: string) => {
      if (selectedDocuments.size === 0) return;

      // Get document IDs in display order for consistent Doc 1, Doc 2 numbering
      const orderedDocIds = getOrderedSelectedDocIds();

      // Show user message immediately (optimistic)
      const tempMessageId = uuidv4();
      const userMessage: ChatMessage = {
        id: tempMessageId,
        session_id: sessionId || 'pending',
        role: 'user',
        content,
        sources: null,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMessage]);
      setIsLoading(true);
      setStreamingMessage('');

      try {
        let currentSessionId = sessionId;
        if (!currentSessionId) {
          const session = await createChatSession(
            project?.name || 'Chat',
            orderedDocIds,
            projectId
          );
          currentSessionId = session.id;
          setSessionId(currentSessionId);
          // Refresh sessions list
          loadChatSessions();
        }

        let fullResponse = '';
        let sources: SourceReference[] = [];

        for await (const chunk of sendMessage(
          currentSessionId,
          content,
          orderedDocIds
        )) {
          if (chunk.type === 'status') {
            setStreamingStatus(chunk.status || null);
          } else if (chunk.type === 'content') {
            setStreamingStatus(null); // Clear status once content starts
            fullResponse += chunk.content || '';
            setStreamingMessage(fullResponse);
          } else if (chunk.type === 'sources') {
            sources = chunk.sources || [];
          }
        }

        const assistantMessage: ChatMessage = {
          id: uuidv4(),
          session_id: currentSessionId,
          role: 'assistant',
          content: fullResponse,
          sources,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, assistantMessage]);

        // Update message count in sessions list
        setChatSessions((prev) =>
          prev.map((s) =>
            s.id === currentSessionId
              ? { ...s, message_count: (s.message_count || 0) + 2, preview: content }
              : s
          )
        );
      } catch (error) {
        console.error('Failed to send message:', error);

        const errorMessage: ChatMessage = {
          id: uuidv4(),
          session_id: sessionId || '',
          role: 'assistant',
          content: 'Sorry, there was an error processing your request. Please try again.',
          sources: null,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, errorMessage]);
      } finally {
        setStreamingMessage(null);
        setStreamingStatus(null);
        setIsLoading(false);
      }
    },
    [sessionId, selectedDocuments, project, getOrderedSelectedDocIds]
  );

  // Chat refresh handler
  const handleRefreshChat = () => {
    setSessionId(null);
    setMessages([]);
    setStreamingMessage(null);
    setStreamingStatus(null);
  };

  // Studio handlers
  const handleSummaryComplete = (summary: Summary) => {
    setRecentSummaries((prev) => [summary, ...prev.slice(0, 9)]);
  };

  if (isLoadingProject) {
    return (
      <div className="h-screen flex items-center justify-center bg-gray-50">
        <div className="flex items-center space-x-2 text-gray-500">
          <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span>Loading project...</span>
        </div>
      </div>
    );
  }

  return (
    <main className="h-screen flex flex-col">
      {/* Project Header */}
      <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center space-x-4">
        <button
          onClick={() => router.push('/')}
          className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
          title="Back to projects"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-lg font-semibold text-gray-900">{project?.name}</h1>
          {project?.description && (
            <p className="text-sm text-gray-500">{project.description}</p>
          )}
        </div>
      </header>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel - Sources (25%) */}
        <div className="w-1/4 min-w-[280px] max-w-[400px]">
          <SourcePanel
            documents={documents}
            selectedDocuments={selectedDocuments}
            onUpload={handleUpload}
            onDelete={handleDelete}
            onSelectDocument={handleSelectDocument}
            onSelectAll={handleSelectAll}
            isUploading={isUploading}
            uploadProgress={uploadProgress}
          />
        </div>

        {/* Center Panel - Chat (50%) */}
        <div className="flex-1 border-x border-gray-200">
          <ChatPanel
            messages={messages}
            streamingMessage={streamingMessage}
            streamingStatus={streamingStatus}
            selectedDocumentCount={selectedDocuments.size}
            onSendMessage={handleSendMessage}
            onRefresh={handleRefreshChat}
            isLoading={isLoading}
            isLoadingSession={isLoadingSession}
            chatSessions={chatSessions}
            currentSessionId={sessionId}
            onSelectSession={loadSession}
          />
        </div>

        {/* Right Panel - Studio (25%) */}
        <div className="w-1/4 min-w-[280px] max-w-[400px]">
          <StudioPanel
            selectedDocumentIds={getOrderedSelectedDocIds()}
            selectedDocumentCount={selectedDocuments.size}
            selectedDocumentNames={documents.filter(d => selectedDocuments.has(d.id)).map(d => d.original_name)}
            recentSummaries={recentSummaries}
            onSummaryComplete={handleSummaryComplete}
          />
        </div>
      </div>
    </main>
  );
}
