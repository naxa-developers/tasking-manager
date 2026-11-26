// Shared state helpers for the two chat surfaces (floating launcher and the
// full-page chat), so both read the API the same way.
import { streamRagSessionChat } from '../../api/rag';

// What the turn is doing before the first answer token arrives.
export const statusText = (status) => {
  switch (status?.stage) {
    case 'understanding':
      return 'Reading your question…';
    case 'searching_docs':
      return 'Searching the guides…';
    case 'checking_live_data':
      return status.project_id
        ? `Checking project #${status.project_id}…`
        : 'Checking live Tasking Manager data…';
    default:
      return 'Thinking…';
  }
};

// The API returns turns (question + answer); the UI shows messages.
export const turnsToMessages = (turns) =>
  (turns || [])
    .flatMap((t) => [
      { role: 'user', content: t.question },
      { role: 'assistant', content: t.answer },
    ])
    .filter((m) => m.content);

const answering = (messages) => {
  const last = messages[messages.length - 1];
  return Boolean(last && last.role === 'assistant' && last.streaming);
};

const patchAnswer = (messages, patch) => {
  if (!answering(messages)) return messages;
  const copy = [...messages];
  copy[copy.length - 1] = { ...copy[copy.length - 1], ...patch };
  return copy;
};

// The answer so far, as the last message.
export const withAnswerText = (messages, text) =>
  answering(messages)
    ? patchAnswer(messages, { content: text })
    : [...messages, { role: 'assistant', content: text, streaming: true }];

export const endStreaming = (messages) => patchAnswer(messages, { streaming: false });

export const markAnswerFailed = (messages) =>
  patchAnswer(messages, { streaming: false, isError: true });

// Stream one answer into the message list. Resolves to "ok", "error", or
// "gone": the server no longer has this conversation for this account (404,
// e.g. it was deleted, belongs to another account, or the database changed).
// Nothing is shown for "gone", so the caller can start a new conversation and
// ask again.
export const streamAnswer = ({
  token,
  locale,
  sessionId,
  question,
  setMessages,
  setError,
  setStatus,
}) => {
  let text = '';
  let outcome = 'ok';
  return streamRagSessionChat(
    token,
    locale,
    sessionId,
    { question },
    (delta) => {
      text += delta;
      setMessages((m) => withAnswerText(m, text));
    },
    null,
    (err, info) => {
      if (info?.status === 404 && !text) {
        outcome = 'gone';
        return;
      }
      outcome = 'error';
      setError(err);
      setMessages(markAnswerFailed);
    },
    setStatus,
  ).then(() => {
    setMessages(endStreaming);
    return outcome;
  });
};
