import {
  createProject,
  getProjects,
  getProject,
  updateProject,
  deleteProject,
  createChatSession,
  getChatSession,
  getProjectSessions,
  getDocuments,
  deleteDocument,
  getAllSummaries,
  downloadPdf,
} from '@/lib/api';

// Mock fetch globally
const mockFetch = jest.fn();
global.fetch = mockFetch;

// Helper to create mock response
const createMockResponse = (data: any, ok = true, status = 200) => ({
  ok,
  status,
  json: jest.fn().mockResolvedValue(data),
});

describe('API Client', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Project API', () => {
    describe('createProject', () => {
      it('creates a project successfully', async () => {
        const projectData = { id: '1', name: 'Test Project', description: 'Description' };
        mockFetch.mockResolvedValueOnce(createMockResponse(projectData));

        const result = await createProject('Test Project', 'Description');

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/projects/'),
          expect.objectContaining({
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: 'Test Project', description: 'Description' }),
          })
        );
        expect(result).toEqual(projectData);
      });

      it('throws error on failure', async () => {
        mockFetch.mockResolvedValueOnce(
          createMockResponse({ detail: 'Creation failed' }, false, 400)
        );

        await expect(createProject('Test', 'Desc')).rejects.toThrow('Creation failed');
      });
    });

    describe('getProjects', () => {
      it('fetches all projects', async () => {
        const projects = [{ id: '1', name: 'Project 1' }, { id: '2', name: 'Project 2' }];
        mockFetch.mockResolvedValueOnce(createMockResponse(projects));

        const result = await getProjects();

        expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/projects/'));
        expect(result).toEqual(projects);
      });
    });

    describe('getProject', () => {
      it('fetches a specific project with documents', async () => {
        const project = { id: '1', name: 'Project', documents: [] };
        mockFetch.mockResolvedValueOnce(createMockResponse(project));

        const result = await getProject('1');

        expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/projects/1'));
        expect(result).toEqual(project);
      });

      it('throws error when project not found', async () => {
        mockFetch.mockResolvedValueOnce(
          createMockResponse({ detail: 'Not found' }, false, 404)
        );

        await expect(getProject('invalid-id')).rejects.toThrow('Not found');
      });
    });

    describe('updateProject', () => {
      it('updates a project', async () => {
        const updatedProject = { id: '1', name: 'Updated Name' };
        mockFetch.mockResolvedValueOnce(createMockResponse(updatedProject));

        const result = await updateProject('1', { name: 'Updated Name' });

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/projects/1'),
          expect.objectContaining({
            method: 'PUT',
            body: JSON.stringify({ name: 'Updated Name' }),
          })
        );
        expect(result).toEqual(updatedProject);
      });
    });

    describe('deleteProject', () => {
      it('deletes a project', async () => {
        mockFetch.mockResolvedValueOnce(createMockResponse({}, true, 200));

        await expect(deleteProject('1')).resolves.not.toThrow();

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/projects/1'),
          expect.objectContaining({ method: 'DELETE' })
        );
      });
    });
  });

  describe('Chat API', () => {
    describe('createChatSession', () => {
      it('creates a chat session', async () => {
        const session = { id: 'session-1', title: 'Test Chat' };
        mockFetch.mockResolvedValueOnce(createMockResponse(session));

        const result = await createChatSession('Test Chat', ['doc-1'], 'project-1');

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/chat/sessions'),
          expect.objectContaining({
            method: 'POST',
            body: JSON.stringify({
              title: 'Test Chat',
              document_ids: ['doc-1'],
              project_id: 'project-1',
            }),
          })
        );
        expect(result).toEqual(session);
      });

      it('creates a session without optional parameters', async () => {
        const session = { id: 'session-1', title: undefined };
        mockFetch.mockResolvedValueOnce(createMockResponse(session));

        await createChatSession();

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/chat/sessions'),
          expect.objectContaining({
            body: JSON.stringify({
              title: undefined,
              document_ids: undefined,
              project_id: undefined,
            }),
          })
        );
      });
    });

    describe('getChatSession', () => {
      it('fetches a chat session with messages', async () => {
        const session = { id: 'session-1', messages: [], documents: [] };
        mockFetch.mockResolvedValueOnce(createMockResponse(session));

        const result = await getChatSession('session-1');

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/chat/sessions/session-1')
        );
        expect(result).toEqual(session);
      });
    });

    describe('getProjectSessions', () => {
      it('fetches all sessions for a project', async () => {
        const sessions = [{ id: 'session-1' }, { id: 'session-2' }];
        mockFetch.mockResolvedValueOnce(createMockResponse(sessions));

        const result = await getProjectSessions('project-1');

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/chat/sessions/project/project-1')
        );
        expect(result).toEqual(sessions);
      });
    });
  });

  describe('Document API', () => {
    describe('getDocuments', () => {
      it('fetches all documents', async () => {
        const documents = [{ id: 'doc-1', name: 'Doc 1' }];
        mockFetch.mockResolvedValueOnce(createMockResponse(documents));

        const result = await getDocuments();

        expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/documents/'));
        expect(result).toEqual(documents);
      });
    });

    describe('deleteDocument', () => {
      it('deletes a document', async () => {
        mockFetch.mockResolvedValueOnce(createMockResponse({}, true, 200));

        await expect(deleteDocument('doc-1')).resolves.not.toThrow();

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/documents/doc-1'),
          expect.objectContaining({ method: 'DELETE' })
        );
      });
    });
  });

  describe('Actions API', () => {
    describe('getAllSummaries', () => {
      it('fetches all summaries with default limit', async () => {
        const summaries = [{ id: 'summary-1' }];
        mockFetch.mockResolvedValueOnce(createMockResponse(summaries));

        const result = await getAllSummaries();

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/actions/summaries?limit=20')
        );
        expect(result).toEqual(summaries);
      });

      it('fetches summaries with custom limit', async () => {
        const summaries = [{ id: 'summary-1' }];
        mockFetch.mockResolvedValueOnce(createMockResponse(summaries));

        await getAllSummaries(10);

        expect(mockFetch).toHaveBeenCalledWith(
          expect.stringContaining('/actions/summaries?limit=10')
        );
      });
    });
  });

  describe('Utility Functions', () => {
    describe('downloadPdf', () => {
      it('creates and triggers download link', () => {
        // Mock URL.createObjectURL and URL.revokeObjectURL
        const mockCreateObjectURL = jest.fn().mockReturnValue('blob:mock-url');
        const mockRevokeObjectURL = jest.fn();
        global.URL.createObjectURL = mockCreateObjectURL;
        global.URL.revokeObjectURL = mockRevokeObjectURL;

        // Mock document.createElement and related methods
        const mockLink = {
          href: '',
          download: '',
          click: jest.fn(),
        };
        const mockCreateElement = jest.spyOn(document, 'createElement').mockReturnValue(mockLink as any);
        const mockAppendChild = jest.spyOn(document.body, 'appendChild').mockImplementation(() => mockLink as any);
        const mockRemoveChild = jest.spyOn(document.body, 'removeChild').mockImplementation(() => mockLink as any);

        // Test data - valid base64
        const base64Data = 'SGVsbG8gV29ybGQ='; // "Hello World" in base64
        const filename = 'test.pdf';

        downloadPdf(base64Data, filename);

        expect(mockCreateObjectURL).toHaveBeenCalled();
        expect(mockLink.download).toBe(filename);
        expect(mockLink.click).toHaveBeenCalled();
        expect(mockRevokeObjectURL).toHaveBeenCalled();

        // Cleanup
        mockCreateElement.mockRestore();
        mockAppendChild.mockRestore();
        mockRemoveChild.mockRestore();
      });
    });
  });

  describe('Error Handling', () => {
    it('handles network errors', async () => {
      mockFetch.mockRejectedValueOnce(new Error('Network error'));

      await expect(getProjects()).rejects.toThrow('Network error');
    });

    it('handles API errors with detail message', async () => {
      mockFetch.mockResolvedValueOnce(
        createMockResponse({ detail: 'Specific error message' }, false, 500)
      );

      await expect(getProjects()).rejects.toThrow('Specific error message');
    });

    it('handles API errors without detail message', async () => {
      const response = {
        ok: false,
        status: 500,
        json: jest.fn().mockRejectedValue(new Error('Invalid JSON')),
      };
      mockFetch.mockResolvedValueOnce(response);

      await expect(getProjects()).rejects.toThrow('An error occurred');
    });
  });
});

describe('Streaming API', () => {
  describe('sendMessage', () => {
    it('handles streaming response', async () => {
      // This would require more complex mocking of ReadableStream
      // For now, we test the basic structure
      const { sendMessage } = await import('@/lib/api');

      const mockReader = {
        read: jest.fn()
          .mockResolvedValueOnce({
            done: false,
            value: new TextEncoder().encode('data: {"type":"content","content":"Hello"}\n\n'),
          })
          .mockResolvedValueOnce({
            done: false,
            value: new TextEncoder().encode('data: {"type":"done"}\n\n'),
          })
          .mockResolvedValueOnce({ done: true }),
      };

      const mockResponse = {
        ok: true,
        body: {
          getReader: () => mockReader,
        },
      };

      mockFetch.mockResolvedValueOnce(mockResponse);

      const chunks: any[] = [];
      for await (const chunk of sendMessage('session-1', 'Hello', ['doc-1'])) {
        chunks.push(chunk);
      }

      expect(chunks.length).toBeGreaterThan(0);
    });
  });

  describe('summarizeDocumentsWithProgress', () => {
    it('handles streaming progress updates', async () => {
      const { summarizeDocumentsWithProgress } = await import('@/lib/api');

      const mockReader = {
        read: jest.fn()
          .mockResolvedValueOnce({
            done: false,
            value: new TextEncoder().encode('data: {"type":"progress","stage":"Starting","progress":5}\n\n'),
          })
          .mockResolvedValueOnce({
            done: false,
            value: new TextEncoder().encode('data: {"type":"complete","summary":"Done","progress":100}\n\n'),
          })
          .mockResolvedValueOnce({ done: true }),
      };

      const mockResponse = {
        ok: true,
        body: {
          getReader: () => mockReader,
        },
      };

      mockFetch.mockResolvedValueOnce(mockResponse);

      const updates: any[] = [];
      for await (const update of summarizeDocumentsWithProgress(['doc-1'], 'full')) {
        updates.push(update);
      }

      expect(updates.length).toBeGreaterThan(0);
      expect(updates[0].type).toBe('progress');
    });
  });
});
