'use client';

import { useState } from 'react';
import {
  Sparkles,
  FileText,
  Brain,
  ListChecks,
  HelpCircle,
  FileBarChart,
  X,
  Download,
  CheckCircle,
  FileDown,
  Trash2,
} from 'lucide-react';
import { Summary, SummaryProgress } from '@/types';
import ActionCard from './ActionCard';
import { summarizeDocumentsWithProgress, downloadPdf } from '@/lib/api';

interface GeneratedPdf {
  id: string;
  documentName: string;
  summary: string;
  pdf: string;
  createdAt: Date;
}

interface StudioPanelProps {
  selectedDocumentIds: string[];
  selectedDocumentCount: number;
  selectedDocumentNames: string[];
  recentSummaries: Summary[];
  onSummaryComplete: (summary: Summary) => void;
}

export default function StudioPanel({
  selectedDocumentIds,
  selectedDocumentCount,
  selectedDocumentNames,
  recentSummaries,
  onSummaryComplete,
}: StudioPanelProps) {
  const [isSummarizing, setIsSummarizing] = useState(false);
  const [progress, setProgress] = useState<SummaryProgress | null>(null);
  const [activeSummary, setActiveSummary] = useState<Summary | null>(null);
  const [showSummaryModal, setShowSummaryModal] = useState(false);
  const [generatedPdfs, setGeneratedPdfs] = useState<GeneratedPdf[]>([]);

  const handleSummarize = async () => {
    if (selectedDocumentCount === 0) return;

    setIsSummarizing(true);
    setProgress({ type: 'progress', stage: 'Starting', message: 'Initializing...', progress: 0 });

    try {
      for await (const update of summarizeDocumentsWithProgress(
        selectedDocumentIds,
        'full'
      )) {
        console.log('Progress update:', update);
        setProgress(update);

        if (update.type === 'complete' && update.summary && update.pdf) {
          // Add to generated PDFs list
          const newPdf: GeneratedPdf = {
            id: Date.now().toString(),
            documentName: selectedDocumentNames[0] || 'Document',
            summary: update.summary,
            pdf: update.pdf,
            createdAt: new Date(),
          };
          setGeneratedPdfs((prev) => [newPdf, ...prev]);

          // Show modal
          setShowSummaryModal(true);
        }
      }
    } catch (error) {
      console.error('Summarization error:', error);
      setProgress({
        type: 'error',
        message: 'Failed to generate summary. Please try again.',
      });
    } finally {
      setIsSummarizing(false);
    }
  };

  const handleDownloadPdf = (pdf: GeneratedPdf) => {
    const timestamp = pdf.createdAt.toISOString().split('T')[0];
    const safeName = pdf.documentName.replace(/[^a-z0-9]/gi, '_').substring(0, 30);
    downloadPdf(pdf.pdf, `summary-${safeName}-${timestamp}.pdf`);
  };

  const handleRemovePdf = (id: string) => {
    setGeneratedPdfs((prev) => prev.filter((p) => p.id !== id));
  };

  const openSummary = (summary: Summary) => {
    setActiveSummary(summary);
    setShowSummaryModal(true);
  };

  const closeModal = () => {
    setShowSummaryModal(false);
    setActiveSummary(null);
  };

  // Get the latest completed PDF for the modal
  const latestPdf = generatedPdfs[0];

  return (
    <div className="h-full flex flex-col bg-white border-l border-gray-200">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <h2 className="text-lg font-semibold text-gray-900">Studio</h2>
        <p className="text-sm text-gray-500 mt-1">
          Actions and tools for your documents
        </p>
      </div>

      {/* Actions Grid */}
      <div className="p-4 space-y-3">
        <h3 className="text-xs font-medium text-gray-500 uppercase tracking-wide">
          Actions
        </h3>

        <ActionCard
          title="Summarizer"
          description="Generate a comprehensive summary of selected documents"
          icon={FileText}
          onClick={handleSummarize}
          disabled={selectedDocumentCount === 0}
          loading={isSummarizing}
        />

        {/* Progress Display */}
        {isSummarizing && progress && progress.type === 'progress' && (
          <div className="p-3 bg-blue-50 rounded-lg border border-blue-100 animate-pulse">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-blue-700">
                {progress.stage || 'Processing'}
              </span>
              <span className="text-sm text-blue-600">{progress.progress || 0}%</span>
            </div>
            <div className="w-full bg-blue-200 rounded-full h-2.5">
              <div
                className="bg-blue-600 h-2.5 rounded-full transition-all duration-500 ease-out"
                style={{ width: `${progress.progress || 0}%` }}
              />
            </div>
            <p className="text-xs text-blue-600 mt-2">{progress.message || 'Please wait...'}</p>
          </div>
        )}

        {/* Error Display */}
        {progress && progress.type === 'error' && !isSummarizing && (
          <div className="p-3 bg-red-50 rounded-lg border border-red-100">
            <p className="text-sm text-red-600">{progress.message}</p>
          </div>
        )}

        {/* Success Display */}
        {progress && progress.type === 'complete' && !isSummarizing && (
          <div className="p-3 bg-green-50 rounded-lg border border-green-100">
            <div className="flex items-center space-x-2">
              <CheckCircle className="h-4 w-4 text-green-600" />
              <p className="text-sm text-green-600">Summary generated successfully!</p>
            </div>
          </div>
        )}

        <ActionCard
          title="Mind Map"
          description="Create a visual mind map of key concepts"
          icon={Brain}
          comingSoon
        />

        <ActionCard
          title="Flashcards"
          description="Generate flashcards for studying"
          icon={ListChecks}
          comingSoon
        />

        <ActionCard
          title="Quiz"
          description="Create a quiz to test your knowledge"
          icon={HelpCircle}
          comingSoon
        />

        <ActionCard
          title="Report"
          description="Generate a detailed report"
          icon={FileBarChart}
          comingSoon
        />
      </div>

      {/* Generated PDFs Section */}
      {generatedPdfs.length > 0 && (
        <div className="border-t border-gray-200 p-4">
          <h3 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-3">
            Generated PDFs
          </h3>
          <div className="space-y-2 max-h-48 overflow-y-auto">
            {generatedPdfs.map((pdf) => (
              <div
                key={pdf.id}
                className="flex items-center justify-between p-2 bg-green-50 rounded-lg border border-green-100"
              >
                <div className="flex items-center space-x-2 flex-1 min-w-0">
                  <FileDown className="h-4 w-4 text-green-600 flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-gray-700 truncate">
                      {pdf.documentName}
                    </p>
                    <p className="text-xs text-gray-500">
                      {pdf.createdAt.toLocaleTimeString()}
                    </p>
                  </div>
                </div>
                <div className="flex items-center space-x-1">
                  <button
                    onClick={() => handleDownloadPdf(pdf)}
                    className="p-1.5 text-green-600 hover:bg-green-100 rounded transition-colors"
                    title="Download PDF"
                  >
                    <Download className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleRemovePdf(pdf.id)}
                    className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded transition-colors"
                    title="Remove"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent Generations from DB */}
      {recentSummaries.length > 0 && (
        <div className="flex-1 overflow-hidden flex flex-col border-t border-gray-200">
          <div className="p-4 pb-2">
            <h3 className="text-xs font-medium text-gray-500 uppercase tracking-wide">
              Recent Summaries
            </h3>
          </div>

          <div className="flex-1 overflow-y-auto px-4 pb-4 space-y-2">
            {recentSummaries.map((summary) => (
              <button
                key={summary.id}
                onClick={() => openSummary(summary)}
                className="w-full p-3 text-left bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <div className="flex items-center space-x-2">
                  <Sparkles className="h-4 w-4 text-primary-500" />
                  <span className="text-sm font-medium text-gray-700 truncate">
                    Summary ({summary.summary_type})
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-500 line-clamp-2">
                  {summary.content.slice(0, 100)}...
                </p>
                <p className="mt-1 text-xs text-gray-400">
                  {new Date(summary.created_at).toLocaleDateString()}
                </p>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Summary Modal */}
      {showSummaryModal && (activeSummary || latestPdf) && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[80vh] flex flex-col">
            <div className="flex items-center justify-between p-4 border-b border-gray-200">
              <div className="flex items-center space-x-2">
                <CheckCircle className="h-5 w-5 text-green-500" />
                <h3 className="text-lg font-semibold text-gray-900">
                  Summary Complete!
                </h3>
              </div>
              <button
                onClick={closeModal}
                className="p-1 text-gray-400 hover:text-gray-600 transition-colors"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              <div className="prose prose-sm max-w-none">
                <div className="whitespace-pre-wrap text-gray-700">
                  {latestPdf?.summary || activeSummary?.content}
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-gray-200 flex justify-between">
              <button
                onClick={closeModal}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
              >
                Close
              </button>

              {latestPdf?.pdf && (
                <button
                  onClick={() => handleDownloadPdf(latestPdf)}
                  className="flex items-center space-x-2 px-4 py-2 text-sm font-medium text-white bg-primary-600 hover:bg-primary-700 rounded-lg transition-colors"
                >
                  <Download className="h-4 w-4" />
                  <span>Download PDF</span>
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
