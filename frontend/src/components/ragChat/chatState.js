// Shared state helpers for the two chat surfaces (floating launcher and the
// full-page chat), so both read the API the same way.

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
export const turnsToMessages = (turns, sessionId) =>
  (turns || [])
    .flatMap((t) => [
      { role: 'user', content: t.question },
      {
        role: 'assistant',
        content: t.answer,
        turnId: t.id,
        sessionId,
        sources: t.sources || [],
        feedback: t.feedback || null,
      },
    ])
    .filter((m) => m.content);

// Attach the stream's closing meta (turn id, sources) to the answer.
export const withMeta = (messages, meta, sessionId) => {
  const copy = [...messages];
  const last = copy[copy.length - 1];
  if (last && last.role === 'assistant') {
    copy[copy.length - 1] = {
      ...last,
      streaming: false,
      turnId: meta?.turn_id || last.turnId,
      sessionId,
      sources: meta?.sources || [],
    };
  }
  return copy;
};
