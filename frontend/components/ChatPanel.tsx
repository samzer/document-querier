'use client';

import { useState, useRef, useEffect } from 'react';
import { Send, FileText, MessageSquare, RefreshCw } from 'lucide-react';
import { ChatMessage as ChatMessageType } from '@/types';
import ChatMessage from './ChatMessage';

interface ChatPanelProps {
  messages: ChatMessageType[];
  streamingMessage: string | null;
  streamingStatus: 'searching' | 'generating' | null;
  selectedDocumentCount: number;
  onSendMessage: (content: string) => void;
  onRefresh: () => void;
  isLoading: boolean;
}

const SUGGESTED_PROMPTS = [
  'What are the main topics covered in these documents?',
  'Summarize the key findings',
  'What are the most important takeaways?',
  'Are there any contradictions between the documents?',
];

export default function ChatPanel({
  messages,
  streamingMessage,
  streamingStatus,
  selectedDocumentCount,
  onSendMessage,
  onRefresh,
  isLoading,
}: ChatPanelProps) {
  const [inputValue, setInputValue] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingMessage]);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 200)}px`;
    }
  }, [inputValue]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (inputValue.trim() && !isLoading && selectedDocumentCount > 0) {
      onSendMessage(inputValue.trim());
      setInputValue('');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="h-full flex flex-col bg-white">
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <MessageSquare className="h-5 w-5 text-gray-400" />
            <h2 className="text-lg font-semibold text-gray-900">Chat</h2>
          </div>
          <div className="flex items-center space-x-3">
            {selectedDocumentCount > 0 && (
              <div className="flex items-center space-x-1 text-sm text-gray-500">
                <FileText className="h-4 w-4" />
                <span>{selectedDocumentCount} document{selectedDocumentCount !== 1 ? 's' : ''} selected</span>
              </div>
            )}
            {messages.length > 0 && (
              <button
                onClick={onRefresh}
                disabled={isLoading}
                className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors disabled:opacity-50"
                title="New chat"
              >
                <RefreshCw className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 && !streamingMessage && !isLoading ? (
          <div className="h-full flex flex-col items-center justify-center p-6">
            <MessageSquare className="h-12 w-12 text-gray-300 mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              Start a conversation
            </h3>
            <p className="text-sm text-gray-500 text-center mb-6 max-w-md">
              {selectedDocumentCount > 0
                ? 'Ask questions about your selected documents. Try one of the suggestions below or type your own.'
                : 'Select some documents from the Sources panel to start asking questions.'}
            </p>

            {selectedDocumentCount > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-w-lg w-full">
                {SUGGESTED_PROMPTS.map((prompt, index) => (
                  <button
                    key={index}
                    onClick={() => onSendMessage(prompt)}
                    disabled={isLoading}
                    className="text-left p-3 text-sm text-gray-700 bg-gray-50 hover:bg-gray-100 rounded-lg border border-gray-200 transition-colors disabled:opacity-50"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : messages.length === 0 && isLoading ? (
          <div className="h-full flex flex-col items-center justify-center p-6">
            <div className="flex items-center space-x-2 text-gray-500">
              <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              <span>Starting conversation...</span>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {messages.map((message) => (
              <ChatMessage key={message.id} message={message} />
            ))}

            {/* Streaming message */}
            {(streamingMessage !== null || streamingStatus) && (
              <ChatMessage
                message={{
                  id: 'streaming',
                  session_id: '',
                  role: 'assistant',
                  content: streamingMessage || '',
                  sources: null,
                  created_at: new Date().toISOString(),
                }}
                isStreaming={true}
                streamingStatus={streamingStatus}
              />
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="p-4 border-t border-gray-200">
        <form onSubmit={handleSubmit} className="flex items-end space-x-3">
          <div className="flex-1 relative">
            <textarea
              ref={textareaRef}
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                selectedDocumentCount > 0
                  ? 'Ask a question about your documents...'
                  : 'Select documents to start chatting'
              }
              disabled={isLoading || selectedDocumentCount === 0}
              rows={1}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent disabled:bg-gray-50 disabled:text-gray-500"
            />
          </div>
          <button
            type="submit"
            disabled={!inputValue.trim() || isLoading || selectedDocumentCount === 0}
            className="flex-shrink-0 p-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="h-5 w-5" />
          </button>
        </form>

        {selectedDocumentCount === 0 && (
          <p className="mt-2 text-xs text-gray-500 text-center">
            Select at least one document from the Sources panel to start chatting
          </p>
        )}
      </div>
    </div>
  );
}
