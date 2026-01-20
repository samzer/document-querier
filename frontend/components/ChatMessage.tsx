'use client';

import { useState } from 'react';
import { User, Bot, FileText, ChevronDown, ChevronUp } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { ChatMessage as ChatMessageType, SourceReference } from '@/types';

interface ChatMessageProps {
  message: ChatMessageType;
  isStreaming?: boolean;
  streamingStatus?: 'searching' | 'generating' | null;
}

function SourceCitation({
  sources,
  expanded,
  onToggle,
}: {
  sources: SourceReference[];
  expanded: boolean;
  onToggle: () => void;
}) {
  return (
    <div className="mt-3 border-t border-gray-100 pt-3">
      <button
        onClick={onToggle}
        className="flex items-center space-x-1 text-xs text-gray-500 hover:text-gray-700"
      >
        <FileText className="h-3 w-3" />
        <span>{sources.length} sources</span>
        {expanded ? (
          <ChevronUp className="h-3 w-3" />
        ) : (
          <ChevronDown className="h-3 w-3" />
        )}
      </button>

      {expanded && (
        <div className="mt-2 space-y-2">
          {sources.map((source, index) => (
            <div
              key={index}
              className="p-2 bg-gray-50 rounded text-xs border border-gray-100"
            >
              <div className="flex items-center space-x-2 mb-1">
                <span className="inline-flex items-center justify-center w-6 h-6 bg-primary-100 text-primary-700 font-semibold rounded text-xs">
                  {source.source_id || index + 1}
                </span>
                <span className="font-medium text-gray-700">
                  {source.document_name}
                </span>
                {source.page_number && (
                  <span className="text-gray-500">
                    {String(source.page_number).includes(',') ? 'Pages' : 'Page'} {source.page_number}
                  </span>
                )}
              </div>
              <p className="text-gray-600 line-clamp-3">{source.chunk_text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ChatMessage({ message, isStreaming, streamingStatus }: ChatMessageProps) {
  const [sourcesExpanded, setSourcesExpanded] = useState(false);
  const isUser = message.role === 'user';

  const getStatusMessage = () => {
    switch (streamingStatus) {
      case 'searching':
        return 'Searching documents...';
      case 'generating':
        return 'Generating response...';
      default:
        return null;
    }
  };

  return (
    <div
      className={`flex space-x-3 ${isUser ? '' : 'bg-gray-50'} p-4 animate-fade-in`}
    >
      {/* Avatar */}
      <div
        className={`flex-shrink-0 h-8 w-8 rounded-full flex items-center justify-center ${
          isUser ? 'bg-primary-100 text-primary-600' : 'bg-gray-200 text-gray-600'
        }`}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="text-sm font-medium text-gray-900 mb-1">
          {isUser ? 'You' : 'Assistant'}
        </div>
        <div className="text-sm text-gray-700 prose prose-sm max-w-none prose-p:my-2 prose-ul:my-2 prose-ol:my-2 prose-li:my-0 prose-headings:my-3 prose-strong:text-gray-900">
          {streamingStatus && !message.content ? (
            <span className="text-gray-500 italic flex items-center">
              <svg className="animate-spin h-4 w-4 mr-2" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              {getStatusMessage()}
            </span>
          ) : (
            <>
              <ReactMarkdown>{message.content}</ReactMarkdown>
              {isStreaming && (
                <span className="inline-flex ml-1">
                  <span className="typing-dot h-1.5 w-1.5 bg-gray-400 rounded-full mr-0.5" />
                  <span className="typing-dot h-1.5 w-1.5 bg-gray-400 rounded-full mr-0.5" />
                  <span className="typing-dot h-1.5 w-1.5 bg-gray-400 rounded-full" />
                </span>
              )}
            </>
          )}
        </div>

        {/* Sources */}
        {!isUser && message.sources && message.sources.length > 0 && (
          <SourceCitation
            sources={message.sources}
            expanded={sourcesExpanded}
            onToggle={() => setSourcesExpanded(!sourcesExpanded)}
          />
        )}
      </div>
    </div>
  );
}
