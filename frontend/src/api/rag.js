import api from './apiClient';
import { API_URL } from '../config';

// Keep in sync with backend chat/constants.py (MAX_QUESTION_CHARS).
export const RAG_MAX_QUESTION_CHARS = 4000;

export const createRagSession = (token, locale, payload = {}) => {
  return api(token, locale)
    .post('rag/sessions', payload)
    .then((res) => res.data);
};

export const listRagSessions = (token, locale, params = {}) => {
  return api(token, locale)
    .get('rag/sessions', { params })
    .then((res) => res.data);
};

export const getRagSession = (token, locale, sessionId) => {
  return api(token, locale)
    .get(`rag/sessions/${sessionId}`)
    .then((res) => res.data);
};

export const deleteRagSession = (token, locale, sessionId) => {
  return api(token, locale)
    .delete(`rag/sessions/${sessionId}`)
    .then((res) => res.data);
};

export const updateRagSession = (token, locale, sessionId, payload) => {
  return api(token, locale)
    .patch(`rag/sessions/${sessionId}`, payload)
    .then((res) => res.data);
};

// A readable message from an error response body. Chat's own errors are
// {Error, SubCode}, TM's error handler wraps others as {error: {message}},
// and FastAPI validation uses {detail}. Never show raw JSON or HTML.
export const apiErrorMessage = (body, status) => {
  let parsed = body;
  if (typeof body === 'string') {
    try {
      parsed = JSON.parse(body);
    } catch (e) {
      parsed = null;
    }
  }
  if (parsed && typeof parsed === 'object') {
    const message =
      parsed.Error ||
      parsed.error?.message ||
      (typeof parsed.detail === 'string' ? parsed.detail : null);
    if (message) return message;
  } else if (typeof body === 'string' && body.trim() && !/^\s*</.test(body)) {
    return body.trim();
  }
  return `Request failed (${status})`;
};

// The same, for a failed axios call (session create/load/list/delete).
export const requestErrorMessage = (err, fallback) =>
  err?.response
    ? apiErrorMessage(err.response.data, err.response.status)
    : err?.message || fallback;

// Parse a Server-Sent Events byte stream. An event's name ("event:") applies
// to the data lines after it until the blank line that ends the event, even
// when the two lines arrive in different network chunks.
export const createSseParser = (onEvent) => {
  let buffer = '';
  let event = 'message';
  return (text) => {
    buffer += text;
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';
    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed === '') {
        event = 'message';
      } else if (trimmed.startsWith('event:')) {
        event = trimmed.slice(6).trim();
      } else if (trimmed.startsWith('data:')) {
        const payloadStr = trimmed.slice(5).trim();
        let data = {};
        try {
          data = JSON.parse(payloadStr);
        } catch (e) {
          data = { raw: payloadStr };
        }
        onEvent(event, data);
      }
    }
  };
};

export const streamRagSessionChat = (
  token,
  locale,
  sessionId,
  payload,
  onDelta,
  onMeta,
  onError,
  onStatus,
) => {
  // Server-Sent Events streaming via fetch (XHR/fetch-based, not EventSource,
  // so we can POST a JSON body).
  const baseURL = typeof API_URL === 'string' ? API_URL : API_URL.toString();
  const url = `${baseURL}rag/sessions/${sessionId}/turns`;
  const headers = {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Token ${token}` }),
    ...(locale && { 'Accept-Language': locale.replace('-', '_') || 'en' }),
  };

  return fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify({ stream: true, ...payload }),
  })
    .then(async (res) => {
      if (!res.ok || !res.body) {
        const errText = await res.text().catch(() => '');
        const error = new Error(apiErrorMessage(errText, res.status));
        // The caller needs the status: 404 means this conversation no longer
        // exists for this account, which it can recover from.
        error.status = res.status;
        throw error;
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      const feed = createSseParser((event, data) => {
        if (event === 'meta') {
          onMeta && onMeta(data);
        } else if (event === 'status') {
          onStatus && onStatus(data);
        } else if (event === 'error') {
          onError && onError(data.error || data);
        } else if (event === 'done') {
          // no-op
        } else {
          onDelta && onDelta(data.delta || '');
        }
      });
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        feed(decoder.decode(value, { stream: true }));
      }
    })
    .catch((err) => {
      onError && onError(err.message || 'Stream failed', { status: err.status });
    });
};
