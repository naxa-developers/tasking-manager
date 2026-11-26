// fetch() responses for the chat stream, for tests.
import { TextDecoder, TextEncoder } from 'util';

if (!global.TextDecoder) global.TextDecoder = TextDecoder;

// A successful response whose body streams the given SSE text.
export const sseResponse = (text) => {
  const chunks = [new TextEncoder().encode(text)];
  return Promise.resolve({
    ok: true,
    status: 200,
    body: {
      getReader: () => ({
        read: () =>
          Promise.resolve(chunks.length ? { done: false, value: chunks.shift() } : { done: true }),
      }),
    },
  });
};

export const errorResponse = (status, body) =>
  Promise.resolve({ ok: false, status, text: () => Promise.resolve(body) });

// What TM's error handler returns for the chat's "Session not found".
export const SESSION_NOT_FOUND = JSON.stringify({
  error: { code: 404, sub_code: 'UNKNOWN_ERROR', message: 'Session not found', details: {} },
});
