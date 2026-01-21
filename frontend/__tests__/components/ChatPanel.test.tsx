import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ChatPanel from '@/components/ChatPanel';
import { ChatMessage, ChatSession } from '@/types';

// Mock data
const mockMessages: ChatMessage[] = [
  {
    id: '1',
    session_id: 'session-1',
    role: 'user',
    content: 'What is this document about?',
    sources: null,
    created_at: new Date().toISOString(),
  },
  {
    id: '2',
    session_id: 'session-1',
    role: 'assistant',
    content: 'This document is about testing.',
    sources: [
      {
        source_id: 1,
        document_id: 'doc-1',
        document_name: 'test.pdf',
        page_number: 1,
        chunk_text: 'Sample text from document',
      },
    ],
    created_at: new Date().toISOString(),
  },
];

const mockChatSessions: ChatSession[] = [
  {
    id: 'session-1',
    project_id: 'project-1',
    created_at: new Date().toISOString(),
    title: 'Test Chat',
    message_count: 2,
    preview: 'What is this document about?',
  },
];

const defaultProps = {
  messages: [],
  streamingMessage: null,
  streamingStatus: null as 'searching' | 'generating' | null,
  selectedDocumentCount: 2,
  onSendMessage: jest.fn(),
  onRefresh: jest.fn(),
  isLoading: false,
  chatSessions: [],
  currentSessionId: null,
  onSelectSession: jest.fn(),
};

describe('ChatPanel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Empty State', () => {
    it('renders empty state when no messages', () => {
      render(<ChatPanel {...defaultProps} />);

      expect(screen.getByText('Start a conversation')).toBeInTheDocument();
    });

    it('shows suggested prompts when documents are selected', () => {
      render(<ChatPanel {...defaultProps} selectedDocumentCount={2} />);

      expect(screen.getByText('What are the main topics covered in these documents?')).toBeInTheDocument();
      expect(screen.getByText('Summarize the key findings')).toBeInTheDocument();
    });

    it('shows message to select documents when none selected', () => {
      render(<ChatPanel {...defaultProps} selectedDocumentCount={0} />);

      expect(screen.getByText(/Select some documents/i)).toBeInTheDocument();
    });
  });

  describe('Messages Display', () => {
    it('renders messages correctly', () => {
      render(<ChatPanel {...defaultProps} messages={mockMessages} />);

      expect(screen.getByText('What is this document about?')).toBeInTheDocument();
      expect(screen.getByText('This document is about testing.')).toBeInTheDocument();
    });

    it('shows source citations on assistant messages', () => {
      render(<ChatPanel {...defaultProps} messages={mockMessages} />);

      expect(screen.getByText(/1 source/i)).toBeInTheDocument();
    });
  });

  describe('Message Input', () => {
    it('allows typing in the input field', async () => {
      const user = userEvent.setup();
      render(<ChatPanel {...defaultProps} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      await user.type(input, 'Hello, world!');

      expect(input).toHaveValue('Hello, world!');
    });

    it('disables input when no documents selected', () => {
      render(<ChatPanel {...defaultProps} selectedDocumentCount={0} />);

      const input = screen.getByPlaceholderText(/Select documents/i);
      expect(input).toBeDisabled();
    });

    it('disables send button when input is empty', () => {
      render(<ChatPanel {...defaultProps} />);

      const sendButton = screen.getByRole('button', { name: '' }); // Send icon button
      expect(sendButton).toBeDisabled();
    });

    it('calls onSendMessage when form is submitted', async () => {
      const user = userEvent.setup();
      const onSendMessage = jest.fn();
      render(<ChatPanel {...defaultProps} onSendMessage={onSendMessage} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      await user.type(input, 'Test message');

      const sendButton = screen.getByRole('button', { name: '' });
      await user.click(sendButton);

      expect(onSendMessage).toHaveBeenCalledWith('Test message');
    });

    it('clears input after sending message', async () => {
      const user = userEvent.setup();
      render(<ChatPanel {...defaultProps} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      await user.type(input, 'Test message');

      const sendButton = screen.getByRole('button', { name: '' });
      await user.click(sendButton);

      expect(input).toHaveValue('');
    });

    it('sends message on Enter key', async () => {
      const user = userEvent.setup();
      const onSendMessage = jest.fn();
      render(<ChatPanel {...defaultProps} onSendMessage={onSendMessage} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      await user.type(input, 'Test message{enter}');

      expect(onSendMessage).toHaveBeenCalledWith('Test message');
    });

    it('does not send on Shift+Enter (allows newline)', async () => {
      const user = userEvent.setup();
      const onSendMessage = jest.fn();
      render(<ChatPanel {...defaultProps} onSendMessage={onSendMessage} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      await user.type(input, 'Test message{shift>}{enter}{/shift}');

      expect(onSendMessage).not.toHaveBeenCalled();
    });
  });

  describe('Suggested Prompts', () => {
    it('sends suggested prompt when clicked', async () => {
      const user = userEvent.setup();
      const onSendMessage = jest.fn();
      render(<ChatPanel {...defaultProps} onSendMessage={onSendMessage} />);

      const suggestedPrompt = screen.getByText('What are the main topics covered in these documents?');
      await user.click(suggestedPrompt);

      expect(onSendMessage).toHaveBeenCalledWith('What are the main topics covered in these documents?');
    });
  });

  describe('Loading State', () => {
    it('shows loading state when isLoading is true', () => {
      render(<ChatPanel {...defaultProps} isLoading={true} messages={[]} />);

      expect(screen.getByText('Starting conversation...')).toBeInTheDocument();
    });

    it('disables input during loading', () => {
      render(<ChatPanel {...defaultProps} isLoading={true} messages={mockMessages} />);

      const input = screen.getByPlaceholderText(/Ask a question/i);
      expect(input).toBeDisabled();
    });
  });

  describe('Streaming Message', () => {
    it('shows streaming message when present', () => {
      render(
        <ChatPanel
          {...defaultProps}
          messages={mockMessages}
          streamingMessage="This is being typed..."
        />
      );

      expect(screen.getByText('This is being typed...')).toBeInTheDocument();
    });

    it('shows searching status', () => {
      render(
        <ChatPanel
          {...defaultProps}
          messages={mockMessages}
          streamingStatus="searching"
        />
      );

      // Should show some indication of searching
      expect(screen.getByText(/searching/i) || screen.getByRole('status')).toBeTruthy();
    });
  });

  describe('Chat History', () => {
    it('shows history button when sessions exist', () => {
      render(<ChatPanel {...defaultProps} chatSessions={mockChatSessions} />);

      expect(screen.getByText('History')).toBeInTheDocument();
    });

    it('opens history dropdown when clicked', async () => {
      const user = userEvent.setup();
      render(<ChatPanel {...defaultProps} chatSessions={mockChatSessions} />);

      const historyButton = screen.getByText('History');
      await user.click(historyButton);

      expect(screen.getByText('Previous Conversations')).toBeInTheDocument();
    });

    it('calls onSelectSession when a session is selected', async () => {
      const user = userEvent.setup();
      const onSelectSession = jest.fn();
      render(
        <ChatPanel
          {...defaultProps}
          chatSessions={mockChatSessions}
          onSelectSession={onSelectSession}
        />
      );

      const historyButton = screen.getByText('History');
      await user.click(historyButton);

      const sessionButton = screen.getByText('What is this document about?');
      await user.click(sessionButton);

      expect(onSelectSession).toHaveBeenCalledWith('session-1');
    });
  });

  describe('Refresh Button', () => {
    it('shows refresh button when messages exist', () => {
      render(<ChatPanel {...defaultProps} messages={mockMessages} />);

      const refreshButton = screen.getByTitle('New chat');
      expect(refreshButton).toBeInTheDocument();
    });

    it('calls onRefresh when clicked', async () => {
      const user = userEvent.setup();
      const onRefresh = jest.fn();
      render(<ChatPanel {...defaultProps} messages={mockMessages} onRefresh={onRefresh} />);

      const refreshButton = screen.getByTitle('New chat');
      await user.click(refreshButton);

      expect(onRefresh).toHaveBeenCalled();
    });
  });

  describe('Document Count', () => {
    it('shows document count in header', () => {
      render(<ChatPanel {...defaultProps} selectedDocumentCount={3} />);

      expect(screen.getByText('3 documents selected')).toBeInTheDocument();
    });

    it('shows singular form for one document', () => {
      render(<ChatPanel {...defaultProps} selectedDocumentCount={1} />);

      expect(screen.getByText('1 document selected')).toBeInTheDocument();
    });
  });
});
