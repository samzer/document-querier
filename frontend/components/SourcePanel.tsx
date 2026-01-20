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
  Upload,
  Database,
} from 'lucide-react';
import { Document } from '@/types';
import { UploadProgress } from '@/lib/api';
import DocumentUploader from './DocumentUploader';

interface SourcePanelProps {
  documents: Document[];
  selectedDocuments: Set<string>;
  onUpload: (files: File[]) => void;
  onDelete: (id: string) => void;
  onSelectDocument: (id: string) => void;
  onSelectAll: () => void;
  isUploading: boolean;
  uploadProgress: Map<string, UploadProgress>;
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

function UploadProgressItem({ progress }: { progress: UploadProgress }) {
  const getPhaseInfo = () => {
    switch (progress.phase) {
      case 'uploading':
        return {
          icon: <Upload className="h-3 w-3 animate-pulse" />,
          label: 'Uploading',
          color: 'bg-blue-500',
        };
      case 'processing':
        return {
          icon: <Database className="h-3 w-3 animate-pulse" />,
          label: 'Processing',
          color: 'bg-yellow-500',
        };
      case 'complete':
        return {
          icon: <Check className="h-3 w-3" />,
          label: 'Complete',
          color: 'bg-green-500',
        };
      case 'error':
        return {
          icon: <AlertCircle className="h-3 w-3" />,
          label: 'Error',
          color: 'bg-red-500',
        };
    }
  };

  const phaseInfo = getPhaseInfo();
  const showProgress = progress.phase === 'uploading';

  return (
    <div className="px-4 py-3 bg-gray-50 border-b border-gray-100">
      <div className="flex items-center space-x-3">
        <div className="flex-shrink-0">
          <FileText className="h-4 w-4 text-gray-400" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-gray-900 truncate">
            {progress.fileName}
          </p>
          <div className="mt-1 flex items-center space-x-2">
            <span className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded-full text-white ${phaseInfo.color}`}>
              {phaseInfo.icon}
              <span className="ml-1">{phaseInfo.label}</span>
              {showProgress && <span className="ml-1">{progress.uploadProgress}%</span>}
            </span>
          </div>
          {showProgress && (
            <div className="mt-2 w-full bg-gray-200 rounded-full h-1.5">
              <div
                className={`h-1.5 rounded-full transition-all duration-300 ${phaseInfo.color}`}
                style={{ width: `${progress.uploadProgress}%` }}
              />
            </div>
          )}
          {progress.phase === 'processing' && (
            <div className="mt-2 w-full bg-gray-200 rounded-full h-1.5 overflow-hidden">
              <div className="h-1.5 bg-yellow-500 rounded-full animate-indeterminate" />
            </div>
          )}
          {progress.error && (
            <p className="mt-1 text-xs text-red-600">{progress.error}</p>
          )}
        </div>
      </div>
    </div>
  );
}

export default function SourcePanel({
  documents,
  selectedDocuments,
  onUpload,
  onDelete,
  onSelectDocument,
  onSelectAll,
  isUploading,
  uploadProgress,
}: SourcePanelProps) {
  const [isSourcesExpanded, setIsSourcesExpanded] = useState(true);
  const allSelected = documents.length > 0 && selectedDocuments.size === documents.length;
  const readyDocuments = documents.filter((d) => d.status === 'ready');
  const progressItems = Array.from(uploadProgress.values());

  // Create a mapping of document ID to Doc number for selected documents
  // Based on the order they appear in the documents list
  const selectedDocIds = documents
    .filter((d) => selectedDocuments.has(d.id))
    .map((d) => d.id);
  const docIdToNumber = new Map(selectedDocIds.map((id, idx) => [id, idx + 1]));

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
            {/* Upload Progress Items */}
            {progressItems.length > 0 && (
              <div className="border-b border-gray-200">
                {progressItems.map((progress) => (
                  <UploadProgressItem key={progress.fileName} progress={progress} />
                ))}
              </div>
            )}

            {documents.length === 0 && progressItems.length === 0 ? (
              <div className="p-4 text-center text-gray-500 text-sm">
                No documents uploaded yet
              </div>
            ) : documents.length > 0 ? (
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
                  {documents.map((doc) => {
                    const docNumber = docIdToNumber.get(doc.id);
                    const isSelected = selectedDocuments.has(doc.id);

                    return (
                      <div
                        key={doc.id}
                        className={`px-4 py-3 hover:bg-gray-50 transition-colors ${isSelected ? 'bg-primary-50/50' : ''}`}
                      >
                        <div className="flex items-start space-x-3">
                          {doc.status === 'ready' && (
                            <input
                              type="checkbox"
                              checked={isSelected}
                              onChange={() => onSelectDocument(doc.id)}
                              className="mt-1 h-4 w-4 text-primary-600 rounded border-gray-300 focus:ring-primary-500"
                            />
                          )}
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center space-x-2">
                              {docNumber && (
                                <span className="inline-flex items-center justify-center w-6 h-6 bg-primary-100 text-primary-700 font-semibold rounded text-xs flex-shrink-0">
                                  {docNumber}
                                </span>
                              )}
                              {!docNumber && (
                                <FileText className="h-4 w-4 text-gray-400 flex-shrink-0" />
                              )}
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
                    );
                  })}
                </div>
              </>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
