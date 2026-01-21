import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import StudioPanel from '@/components/StudioPanel';
import { Summary } from '@/types';

// Mock the API
jest.mock('@/lib/api', () => ({
  summarizeDocumentsWithProgress: jest.fn(),
  downloadPdf: jest.fn(),
}));

import { summarizeDocumentsWithProgress, downloadPdf } from '@/lib/api';

const mockSummaries: Summary[] = [
  {
    id: 'summary-1',
    document_id: 'doc-1',
    summary_type: 'full',
    content: 'This is a test summary of the document covering main topics...',
    created_at: new Date().toISOString(),
  },
];

const defaultProps = {
  selectedDocumentIds: [],
  selectedDocumentCount: 0,
  selectedDocumentNames: [],
  recentSummaries: [],
  onSummaryComplete: jest.fn(),
};

describe('StudioPanel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Header', () => {
    it('renders Studio header', () => {
      render(<StudioPanel {...defaultProps} />);

      expect(screen.getByText('Studio')).toBeInTheDocument();
      expect(screen.getByText('Actions and tools for your documents')).toBeInTheDocument();
    });
  });

  describe('Actions Section', () => {
    it('shows Summarizer action card', () => {
      render(<StudioPanel {...defaultProps} />);

      expect(screen.getByText('Summarizer')).toBeInTheDocument();
      expect(screen.getByText(/Generate a comprehensive summary/i)).toBeInTheDocument();
    });

    it('shows Coming Soon actions', () => {
      render(<StudioPanel {...defaultProps} />);

      expect(screen.getByText('Mind Map')).toBeInTheDocument();
      expect(screen.getByText('Flashcards')).toBeInTheDocument();
      expect(screen.getByText('Quiz')).toBeInTheDocument();
      expect(screen.getByText('Report')).toBeInTheDocument();

      // All should show Coming Soon
      expect(screen.getAllByText('Coming Soon').length).toBeGreaterThanOrEqual(4);
    });
  });

  describe('Summarizer Action', () => {
    it('disables summarizer when no documents selected', () => {
      render(<StudioPanel {...defaultProps} selectedDocumentCount={0} />);

      // The summarizer card should be disabled or show a disabled state
      const summarizerCard = screen.getByText('Summarizer').closest('button');
      expect(summarizerCard).toBeDisabled();
    });

    it('enables summarizer when documents are selected', () => {
      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      expect(summarizerCard).not.toBeDisabled();
    });

    it('starts summarization when clicked', async () => {
      const user = userEvent.setup();

      // Mock the async generator
      const mockGenerator = (async function* () {
        yield { type: 'progress', stage: 'Starting', progress: 5 };
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(summarizeDocumentsWithProgress).toHaveBeenCalledWith(['doc-1'], 'full');
      });
    });

    it('shows progress during summarization', async () => {
      const user = userEvent.setup();

      // Create a controlled async generator
      let resolveProgress: () => void;
      const progressPromise = new Promise<void>(resolve => {
        resolveProgress = resolve;
      });

      const mockGenerator = (async function* () {
        yield { type: 'progress', stage: 'Analyzing', progress: 50, message: 'Processing...' };
        await progressPromise;
        yield { type: 'complete', summary: 'Test', pdf: 'base64', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Analyzing')).toBeInTheDocument();
        expect(screen.getByText('50%')).toBeInTheDocument();
      });

      resolveProgress!();
    });

    it('shows error message on failure', async () => {
      const user = userEvent.setup();

      (summarizeDocumentsWithProgress as jest.Mock).mockImplementation(() => {
        throw new Error('API Error');
      });

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText(/Failed to generate summary/i)).toBeInTheDocument();
      });
    });

    it('shows success message after completion', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText(/Summary generated successfully/i)).toBeInTheDocument();
      });
    });
  });

  describe('Generated PDFs Section', () => {
    it('shows generated PDFs after summarization', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Generated PDFs')).toBeInTheDocument();
        expect(screen.getByText('test.pdf')).toBeInTheDocument();
      });
    });

    it('calls downloadPdf when download button is clicked', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Generated PDFs')).toBeInTheDocument();
      });

      // Find and click download button
      const downloadButtons = screen.getAllByTitle('Download PDF');
      await user.click(downloadButtons[0]);

      expect(downloadPdf).toHaveBeenCalled();
    });

    it('removes PDF from list when remove button is clicked', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Generated PDFs')).toBeInTheDocument();
      });

      // Find and click remove button
      const removeButton = screen.getByTitle('Remove');
      await user.click(removeButton);

      await waitFor(() => {
        expect(screen.queryByText('Generated PDFs')).not.toBeInTheDocument();
      });
    });
  });

  describe('Recent Summaries Section', () => {
    it('shows recent summaries when available', () => {
      render(
        <StudioPanel
          {...defaultProps}
          recentSummaries={mockSummaries}
        />
      );

      expect(screen.getByText('Recent Summaries')).toBeInTheDocument();
      expect(screen.getByText(/Summary \(full\)/i)).toBeInTheDocument();
    });

    it('does not show recent summaries section when empty', () => {
      render(<StudioPanel {...defaultProps} recentSummaries={[]} />);

      expect(screen.queryByText('Recent Summaries')).not.toBeInTheDocument();
    });

    it('opens summary modal when recent summary is clicked', async () => {
      const user = userEvent.setup();

      render(
        <StudioPanel
          {...defaultProps}
          recentSummaries={mockSummaries}
        />
      );

      const summaryButton = screen.getByText(/Summary \(full\)/i);
      await user.click(summaryButton);

      // Modal should open
      await waitFor(() => {
        expect(screen.getByText('Summary Complete!')).toBeInTheDocument();
      });
    });
  });

  describe('Summary Modal', () => {
    it('shows summary content in modal', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'This is the full summary text.', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Summary Complete!')).toBeInTheDocument();
        expect(screen.getByText('This is the full summary text.')).toBeInTheDocument();
      });
    });

    it('closes modal when close button is clicked', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Summary Complete!')).toBeInTheDocument();
      });

      const closeButton = screen.getByText('Close');
      await user.click(closeButton);

      await waitFor(() => {
        expect(screen.queryByText('Summary Complete!')).not.toBeInTheDocument();
      });
    });

    it('has download PDF button in modal', async () => {
      const user = userEvent.setup();

      const mockGenerator = (async function* () {
        yield { type: 'complete', summary: 'Test summary', pdf: 'base64pdf', progress: 100 };
      })();

      (summarizeDocumentsWithProgress as jest.Mock).mockReturnValue(mockGenerator);

      render(
        <StudioPanel
          {...defaultProps}
          selectedDocumentIds={['doc-1']}
          selectedDocumentCount={1}
          selectedDocumentNames={['test.pdf']}
        />
      );

      const summarizerCard = screen.getByText('Summarizer').closest('button');
      await user.click(summarizerCard!);

      await waitFor(() => {
        expect(screen.getByText('Download PDF')).toBeInTheDocument();
      });
    });
  });
});
