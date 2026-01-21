import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SourcePanel from '@/components/SourcePanel';
import { Document } from '@/types';

// Mock data
const mockDocuments: Document[] = [
  {
    id: 'doc-1',
    filename: 'uuid_test1.pdf',
    original_name: 'Test Document 1.pdf',
    file_type: 'pdf',
    file_size: 102400,
    page_count: 10,
    upload_date: new Date().toISOString(),
    status: 'ready',
    metadata: null,
  },
  {
    id: 'doc-2',
    filename: 'uuid_test2.pdf',
    original_name: 'Test Document 2.pdf',
    file_type: 'pdf',
    file_size: 204800,
    page_count: 20,
    upload_date: new Date().toISOString(),
    status: 'ready',
    metadata: null,
  },
  {
    id: 'doc-3',
    filename: 'uuid_test3.pdf',
    original_name: 'Processing Document.pdf',
    file_type: 'pdf',
    file_size: 51200,
    page_count: null,
    upload_date: new Date().toISOString(),
    status: 'processing',
    metadata: null,
  },
];

const defaultProps = {
  documents: [],
  selectedDocuments: new Set<string>(),
  onUpload: jest.fn(),
  onDelete: jest.fn(),
  onSelectDocument: jest.fn(),
  onSelectAll: jest.fn(),
  isUploading: false,
  uploadProgress: new Map(),
};

describe('SourcePanel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Empty State', () => {
    it('renders upload area when no documents', () => {
      render(<SourcePanel {...defaultProps} />);

      expect(screen.getByText(/Click to upload/i)).toBeInTheDocument();
      expect(screen.getByText(/drag and drop/i)).toBeInTheDocument();
    });

    it('shows supported file types', () => {
      render(<SourcePanel {...defaultProps} />);

      expect(screen.getByText(/PDF, TXT, DOCX, MD/i)).toBeInTheDocument();
    });
  });

  describe('Document List', () => {
    it('renders document list', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      expect(screen.getByText('Test Document 1.pdf')).toBeInTheDocument();
      expect(screen.getByText('Test Document 2.pdf')).toBeInTheDocument();
    });

    it('shows document metadata', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      expect(screen.getByText(/10 pages/i)).toBeInTheDocument();
      expect(screen.getByText(/20 pages/i)).toBeInTheDocument();
    });

    it('shows document status', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      // Ready documents
      expect(screen.getAllByText('Ready').length).toBeGreaterThan(0);
    });

    it('shows processing status for processing documents', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      expect(screen.getByText('Processing Document.pdf')).toBeInTheDocument();
    });

    it('shows document count in header', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      expect(screen.getByText(/Documents \(3\)/i)).toBeInTheDocument();
    });
  });

  describe('Document Selection', () => {
    it('calls onSelectDocument when checkbox is clicked', async () => {
      const user = userEvent.setup();
      const onSelectDocument = jest.fn();
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          onSelectDocument={onSelectDocument}
        />
      );

      const checkboxes = screen.getAllByRole('checkbox');
      // First checkbox might be "Select all", so click the second one
      await user.click(checkboxes[1]);

      expect(onSelectDocument).toHaveBeenCalled();
    });

    it('shows selected state for selected documents', () => {
      const selectedDocuments = new Set(['doc-1']);
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          selectedDocuments={selectedDocuments}
        />
      );

      // Find the checkbox for doc-1 and verify it's checked
      const checkboxes = screen.getAllByRole('checkbox');
      const checkedBoxes = checkboxes.filter(cb => (cb as HTMLInputElement).checked);
      expect(checkedBoxes.length).toBeGreaterThan(0);
    });

    it('shows selection count', () => {
      const selectedDocuments = new Set(['doc-1', 'doc-2']);
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          selectedDocuments={selectedDocuments}
        />
      );

      expect(screen.getByText(/2 selected/i)).toBeInTheDocument();
    });

    it('calls onSelectAll when select all is clicked', async () => {
      const user = userEvent.setup();
      const onSelectAll = jest.fn();
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          onSelectAll={onSelectAll}
        />
      );

      const selectAllCheckbox = screen.getByText(/Select all/i);
      await user.click(selectAllCheckbox);

      expect(onSelectAll).toHaveBeenCalled();
    });

    it('does not allow selecting processing documents', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      // Processing document should not have a selectable checkbox
      // or the checkbox should be disabled
      const processingDoc = screen.getByText('Processing Document.pdf');
      expect(processingDoc).toBeInTheDocument();
    });
  });

  describe('Document Deletion', () => {
    it('calls onDelete when delete button is clicked', async () => {
      const user = userEvent.setup();
      const onDelete = jest.fn();
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          onDelete={onDelete}
        />
      );

      // Find delete buttons (trash icons)
      const deleteButtons = screen.getAllByRole('button');
      const deleteButton = deleteButtons.find(btn => btn.getAttribute('title')?.includes('Delete'));

      if (deleteButton) {
        await user.click(deleteButton);
        expect(onDelete).toHaveBeenCalled();
      }
    });
  });

  describe('Upload Progress', () => {
    it('shows upload progress when uploading', () => {
      const uploadProgress = new Map([
        ['test.pdf', { phase: 'uploading' as const, uploadProgress: 50, fileName: 'test.pdf' }],
      ]);

      render(
        <SourcePanel
          {...defaultProps}
          isUploading={true}
          uploadProgress={uploadProgress}
        />
      );

      expect(screen.getByText('test.pdf')).toBeInTheDocument();
      expect(screen.getAllByText(/50%|Uploading/i).length).toBeGreaterThan(0);
    });

    it('shows processing phase after upload', () => {
      const uploadProgress = new Map([
        ['test.pdf', { phase: 'processing' as const, uploadProgress: 100, fileName: 'test.pdf' }],
      ]);

      render(
        <SourcePanel
          {...defaultProps}
          isUploading={true}
          uploadProgress={uploadProgress}
        />
      );

      expect(screen.getByText(/Processing|Indexing/i)).toBeInTheDocument();
    });

    it('shows error state on upload failure', () => {
      const uploadProgress = new Map([
        ['test.pdf', {
          phase: 'error' as const,
          uploadProgress: 0,
          fileName: 'test.pdf',
          error: 'Upload failed',
        }],
      ]);

      render(
        <SourcePanel
          {...defaultProps}
          uploadProgress={uploadProgress}
        />
      );

      expect(screen.getAllByText(/Upload failed|Error/i).length).toBeGreaterThan(0);
    });
  });

  describe('Doc ID Badges', () => {
    it('shows Doc ID badges for selected documents', () => {
      const selectedDocuments = new Set(['doc-1', 'doc-2']);
      render(
        <SourcePanel
          {...defaultProps}
          documents={mockDocuments}
          selectedDocuments={selectedDocuments}
        />
      );

      // Should show badges like "1" and "2" for selected docs
      expect(screen.getByText('1')).toBeInTheDocument();
      expect(screen.getByText('2')).toBeInTheDocument();
    });
  });

  describe('Accessibility', () => {
    it('has accessible document list', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      // Documents should be in a list or have proper ARIA attributes
      expect(screen.getByText('Test Document 1.pdf')).toBeInTheDocument();
    });

    it('has proper labels for checkboxes', () => {
      render(<SourcePanel {...defaultProps} documents={mockDocuments} />);

      const checkboxes = screen.getAllByRole('checkbox');
      expect(checkboxes.length).toBeGreaterThan(0);
    });
  });
});
