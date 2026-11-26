import {
  endStreaming,
  markAnswerFailed,
  statusText,
  streamAnswer,
  turnsToMessages,
  withAnswerText,
} from '../chatState';
import { errorResponse, sseResponse, SESSION_NOT_FOUND } from './sseMocks';

describe('chat state helpers', () => {
  it('describes what the turn is doing', () => {
    expect(statusText({ stage: 'checking_live_data', project_id: 42 })).toBe(
      'Checking project #42…',
    );
    expect(statusText(null)).toBe('Thinking…');
  });

  it('turns stored turns into plain messages', () => {
    expect(turnsToMessages([{ id: '11', question: 'q', answer: 'a' }])).toEqual([
      { role: 'user', content: 'q' },
      { role: 'assistant', content: 'a' },
    ]);
  });

  it('grows one streaming answer, then ends or fails it', () => {
    let m = withAnswerText([{ role: 'user', content: 'q' }], 'Map');
    m = withAnswerText(m, 'Map it');
    expect(m).toHaveLength(2);
    expect(m[1]).toEqual({ role: 'assistant', content: 'Map it', streaming: true });
    expect(endStreaming(m)[1].streaming).toBe(false);
    expect(markAnswerFailed(m)[1]).toMatchObject({ streaming: false, isError: true });
  });
});

describe('streamAnswer', () => {
  const originalFetch = global.fetch;
  afterEach(() => {
    global.fetch = originalFetch;
  });

  const run = () => {
    let messages = [{ role: 'user', content: 'q' }];
    const setMessages = (next) => {
      messages = typeof next === 'function' ? next(messages) : next;
    };
    const setError = jest.fn();
    const result = streamAnswer({
      token: 't',
      locale: 'en',
      sessionId: '5',
      question: 'q',
      setMessages,
      setError,
      setStatus: () => {},
    });
    return result.then((outcome) => ({ outcome, messages, setError }));
  };

  it('streams the answer and ends it', async () => {
    global.fetch = jest.fn(() =>
      sseResponse('data: {"delta": "Map the task."}\n\nevent: done\ndata: {}\n\n'),
    );
    const { outcome, messages, setError } = await run();
    expect(outcome).toBe('ok');
    expect(messages[1]).toMatchObject({ content: 'Map the task.', streaming: false });
    expect(setError).not.toHaveBeenCalled();
  });

  it('reports a vanished conversation without showing an error', async () => {
    global.fetch = jest.fn(() => errorResponse(404, SESSION_NOT_FOUND));
    const { outcome, messages, setError } = await run();
    expect(outcome).toBe('gone');
    expect(messages).toHaveLength(1);
    expect(setError).not.toHaveBeenCalled();
  });

  it('shows other failures as a readable message', async () => {
    global.fetch = jest.fn(() =>
      errorResponse(503, JSON.stringify({ Error: 'The assistant is busy.', SubCode: 'RAGBusy' })),
    );
    const { outcome, setError } = await run();
    expect(outcome).toBe('error');
    expect(setError).toHaveBeenCalledWith('The assistant is busy.');
  });
});
