'use client';

import { useState } from 'react';
import {
  FileText,
  Trash2,
  Check,
  Loader2,
  AlertCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Document } from '@/types';
import DocumentUploader from './DocumentUploader';

interface SourcePanelProps {
  documents: Document[];
  selectedDocuments: Set<string>;
  onUpload: (files: File[]) => void;
  onDelete: (id: string) => void;
  onSelectDocument: (id: string) => void;
  onSelectAll: () => void;
  isUploading: boolean;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function StatusBadge({ status }: { status: Document['status'] }) {
  switch (status) {
    case 'processing':
      return (
        <span className="inline-flex items-center px-2 py-0.5 text-xs font-medium bg-yellow-100 text-yellow-800 rounded-full">
          <Loader2 className="h-3 w-3 mr-1 animate-spin" />
          Processing
        </span>
      );
    case 'ready':
      return (
        <span className="inline-flex items-center px-2 py-0.5 text-xs font-medium bg-green-100 text-green-800 rounded-full">
          <Check className="h-3 w-3 mr-1" />
          Ready
        </span>
      );
    case 'error':
      return (
        <span className="inline-flex items-center px-2 py-0.5 text-xs font-medium bg-red-100 text-red-800 rounded-full">
          <AlertCircle className="h-3 w-3 mr-1" />
          Error
        </span>
      );
  }
}

export default function SourcePanel({
  documents,
  selectedDocuments,
  onUpload,
  onDelete,
  onSelectDocument,
  onSelectAll,
  isUploading,
}: SourcePanelProps) {
  const [isSourcesExpanded, setIsSourcesExpanded] = useState(true);
  const allSelected = documents.length > 0 && selectedDocuments.size === documents.length;
  const readyDocuments = documents.filter((d) => d.status === 'ready');

  return (
    <div className="h-full flex flex-col bg-white border-r border-gray-200">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <h2 className="text-lg font-semibold text-gray-900">Sources</h2>
        <p className="text-sm text-gray-500 mt-1">
          Upload and manage your documents
        </p>
      </div>

      {/* Upload Section */}
      <div className="p-4 border-b border-gray-200">
        <DocumentUploader onUpload={onUpload} isUploading={isUploading} />
      </div>

      {/* Documents List */}
      <div className="flex-1 overflow-hidden flex flex-col">
        <button
          onClick={() => setIsSourcesExpanded(!isSourcesExpanded)}
          className="flex items-center justify-between px-4 py-2 bg-gray-50 hover:bg-gray-100 transition-colors"
        >
          <div className="flex items-center space-x-2">
            <span className="text-sm font-medium text-gray-700">
              Documents ({documents.length})
            </span>
            {readyDocuments.length > 0 && (
              <span className="text-xs text-gray-500">
                {selectedDocuments.size} selected
              </span>
            )}
          </div>
          {isSourcesExpanded ? (
            <ChevronUp className="h-4 w-4 text-gray-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-gray-500" />
          )}
        </button>

        {isSourcesExpanded && (
          <div className="flex-1 overflow-y-auto">
            {documents.length === 0 ? (
              <div className="p-4 text-center text-gray-500 text-sm">
                No documents uploaded yet
              </div>
            ) : (
              <>
                {/* Select All */}
                {readyDocuments.length > 0 && (
                  <div className="px-4 py-2 border-b border-gray-100">
                    <label className="flex items-center space-x-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={allSelected}
                        onChange={onSelectAll}
                        className="h-4 w-4 text-primary-600 rounded border-gray-300 focus:ring-primary-500"
                      />
                      <span className="text-sm text-gray-600">Select all sources</span>
                    </label>
                  </div>
                )}

                {/* Document Items */}
                <div className="divide-y divide-gray-100">
                  {documents.map((doc) => (
                    <div
                      key={doc.id}
                      className="px-4 py-3 hover:bg-gray-50 transition-colors"
                    >
                      <div className="flex items-start space-x-3">
                        {doc.status === 'ready' && (
                          <input
                            type="checkbox"
                            checked={selectedDocuments.has(doc.id)}
                            onChange={() => onSelectDocument(doc.id)}
                            className="mt-1 h-4 w-4 text-primary-600 rounded border-gray-300 focus:ring-primary-500"
                          />
                        )}
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center space-x-2">
                            <FileText className="h-4 w-4 text-gray-400 flex-shrink-0" />
                            <span
                              className="text-sm font-medium text-gray-900 truncate"
                              title={doc.original_name}
                            >
                              {doc.original_name}
                            </span>
                          </div>
                          <div className="mt-1 flex items-center space-x-3">
                            <StatusBadge status={doc.status} />
                            <span className="text-xs text-gray-500">
                              {formatFileSize(doc.file_size)}
                            </span>
                            {doc.page_count && (
                              <span className="text-xs text-gray-500">
                                {doc.page_count} pages
                              </span>
                            )}
                          </div>
                        </div>
                        <button
                          onClick={() => onDelete(doc.id)}
                          className="p-1 text-gray-400 hover:text-red-600 transition-colors"
                          title="Delete document"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
