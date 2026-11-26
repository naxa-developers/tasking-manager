import { apiErrorMessage, streamRagSessionChat } from '../rag';

describe('streamRagSessionChat error rendering', () => {
  const noop = () => {};
  const originalFetch = global.fetch;

  afterEach(() => {
    if (originalFetch === undefined) {
      delete global.fetch;
    } else {
      global.fetch = originalFetch;
    }
  });

  const respond = (status, body) =>
    Promise.resolve({
      ok: false,
      status,
      text: () => Promise.resolve(body),
    });

  it('surfaces the API Error field on 422 RAGQuestionTooLong', async () => {
    global.fetch = jest.fn(() =>
      respond(
        422,
        JSON.stringify({
          Error: 'This message is too long for search — please shorten it.',
          SubCode: 'RAGQuestionTooLong',
        }),
      ),
    );
    const onError = jest.fn();

    await streamRagSessionChat('token', 'en', 1, { question: 'q' }, noop, noop, onError);

    expect(onError).toHaveBeenCalledWith(
      'This message is too long for search — please shorten it.',
      { status: 422 },
    );
  });

  it('surfaces the API Error field on 503 RAGRetrievalFailed', async () => {
    global.fetch = jest.fn(() =>
      respond(
        503,
        JSON.stringify({
          Error: 'Knowledge base search is temporarily unavailable. Please try again.',
          SubCode: 'RAGRetrievalFailed',
        }),
      ),
    );
    const onError = jest.fn();

    await streamRagSessionChat('token', 'en', 1, { question: 'q' }, noop, noop, onError);

    expect(onError).toHaveBeenCalledWith(
      'Knowledge base search is temporarily unavailable. Please try again.',
      { status: 503 },
    );
  });

  it('falls back to the raw body for non-JSON error responses', async () => {
    global.fetch = jest.fn(() => respond(500, 'gateway blew up'));
    const onError = jest.fn();

    await streamRagSessionChat('token', 'en', 1, { question: 'q' }, noop, noop, onError);

    expect(onError).toHaveBeenCalledWith('gateway blew up', { status: 500 });
  });

  it("reads TM's wrapped error and passes the status (404 = conversation gone)", async () => {
    global.fetch = jest.fn(() =>
      respond(
        404,
        JSON.stringify({
          error: { code: 404, sub_code: 'UNKNOWN_ERROR', message: 'Session not found' },
        }),
      ),
    );
    const onError = jest.fn();

    await streamRagSessionChat('token', 'en', 1, { question: 'q' }, noop, noop, onError);

    expect(onError).toHaveBeenCalledWith('Session not found', { status: 404 });
  });
});

describe('apiErrorMessage', () => {
  it('never shows raw JSON or an HTML error page', () => {
    expect(apiErrorMessage('{"unexpected": true}', 500)).toBe('Request failed (500)');
    expect(apiErrorMessage('<html><body>502 Bad Gateway</body></html>', 502)).toBe(
      'Request failed (502)',
    );
    expect(apiErrorMessage({ detail: 'Not Found' }, 404)).toBe('Not Found');
    expect(apiErrorMessage('', 504)).toBe('Request failed (504)');
  });
});

describe('createSseParser', () => {
  it('keeps the event name across network chunks until the blank line', () => {
    const { createSseParser } = require('../rag');
    const seen = [];
    const feed = createSseParser((event, data) => seen.push([event, data]));
    feed('data: {"delta": "Hel');
    feed('lo"}\n\nevent: meta\n');
    feed(
      'data: {"turn_id": "7", "sources": []}\n\nevent: status\ndata: {"stage": "understanding"}\n\n',
    );
    feed('data: {"delta": "!"}\n\n');
    expect(seen).toEqual([
      ['message', { delta: 'Hello' }],
      ['meta', { turn_id: '7', sources: [] }],
      ['status', { stage: 'understanding' }],
      ['message', { delta: '!' }],
    ]);
  });
});
