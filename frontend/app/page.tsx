'use client';

import { useState, useEffect, useCallback } from 'react';
import { v4 as uuidv4 } from 'uuid';
import { Document, ChatMessage, Summary, SourceReference } from '@/types';
import SourcePanel from '@/components/SourcePanel';
import ChatPanel from '@/components/ChatPanel';
import StudioPanel from '@/components/StudioPanel';
import {
  uploadDocument,
  getDocuments,
  deleteDocument,
  createChatSession,
  sendMessage,
  pollDocumentStatus,
  getAllSummaries,
} from '@/lib/api';

export default function Home() {
  // Document state
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocuments, setSelectedDocuments] = useState<Set<string>>(new Set());
  const [isUploading, setIsUploading] = useState(false);

  // Chat state
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streamingMessage, setStreamingMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  // Studio state
  const [recentSummaries, setRecentSummaries] = useState<Summary[]>([]);

  // Load initial data
  useEffect(() => {
    loadDocuments();
    loadSummaries();
  }, []);

  const loadDocuments = async () => {
    try {
      const docs = await getDocuments();
      setDocuments(docs);
    } catch (error) {
      console.error('Failed to load documents:', error);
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

  // Document handlers
  const handleUpload = async (files: File[]) => {
    setIsUploading(true);

    for (const file of files) {
      try {
        const doc = await uploadDocument(file);
        setDocuments((prev) => [doc, ...prev]);

        // Poll for processing status
        pollDocumentStatus(
          doc.id,
          (status) => {
            setDocuments((prev) =>
              prev.map((d) =>
                d.id === doc.id ? { ...d, status: status.status as Document['status'] } : d
              )
            );
          },
          2000,
          60
        ).then((finalStatus) => {
          // Refresh document to get full details
          loadDocuments();
        });
      } catch (error) {
        console.error('Failed to upload file:', file.name, error);
      }
    }

    setIsUploading(false);
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
      setSelectedDocuments((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    } catch (error) {
      console.error('Failed to delete document:', error);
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

  // Chat handlers
  const handleSendMessage = useCallback(
    async (content: string) => {
      if (selectedDocuments.size === 0) return;

      setIsLoading(true);
      setStreamingMessage('');

      try {
        // Create session if needed
        let currentSessionId = sessionId;
        if (!currentSessionId) {
          const session = await createChatSession(
            'New Chat',
            Array.from(selectedDocuments)
          );
          currentSessionId = session.id;
          setSessionId(currentSessionId);
        }

        // Add user message to UI
        const userMessage: ChatMessage = {
          id: uuidv4(),
          session_id: currentSessionId,
          role: 'user',
          content,
          sources: null,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, userMessage]);

        // Stream response
        let fullResponse = '';
        let sources: SourceReference[] = [];

        for await (const chunk of sendMessage(
          currentSessionId,
          content,
          Array.from(selectedDocuments)
        )) {
          if (chunk.type === 'content') {
            fullResponse += chunk.content || '';
            setStreamingMessage(fullResponse);
          } else if (chunk.type === 'sources') {
            sources = chunk.sources || [];
          }
        }

        // Add assistant message
        const assistantMessage: ChatMessage = {
          id: uuidv4(),
          session_id: currentSessionId,
          role: 'assistant',
          content: fullResponse,
          sources,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, assistantMessage]);
      } catch (error) {
        console.error('Failed to send message:', error);

        // Add error message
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
        setIsLoading(false);
      }
    },
    [sessionId, selectedDocuments]
  );

  // Chat refresh handler
  const handleRefreshChat = () => {
    setSessionId(null);
    setMessages([]);
    setStreamingMessage(null);
  };

  // Studio handlers
  const handleSummaryComplete = (summary: Summary) => {
    setRecentSummaries((prev) => [summary, ...prev.slice(0, 9)]);
  };

  return (
    <main className="h-screen flex">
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
        />
      </div>

      {/* Center Panel - Chat (50%) */}
      <div className="flex-1 border-x border-gray-200">
        <ChatPanel
          messages={messages}
          streamingMessage={streamingMessage}
          selectedDocumentCount={selectedDocuments.size}
          onSendMessage={handleSendMessage}
          onRefresh={handleRefreshChat}
          isLoading={isLoading}
        />
      </div>

      {/* Right Panel - Studio (25%) */}
      <div className="w-1/4 min-w-[280px] max-w-[400px]">
        <StudioPanel
          selectedDocumentIds={Array.from(selectedDocuments)}
          selectedDocumentCount={selectedDocuments.size}
          selectedDocumentNames={documents.filter(d => selectedDocuments.has(d.id)).map(d => d.original_name)}
          recentSummaries={recentSummaries}
          onSummaryComplete={handleSummaryComplete}
        />
      </div>
    </main>
  );
}
