import React, { useState, useRef, useEffect } from 'react';
import { useSelector } from 'react-redux';
import { FormattedMessage } from 'react-intl';
import {
  createRagSession,
  listRagSessions,
  getRagSession,
  deleteRagSession,
  requestErrorMessage,
  RAG_MAX_QUESTION_CHARS,
} from '../../api/rag';
import { streamAnswer, turnsToMessages } from './chatState';
import { Button } from '../button';
import { ChatMessageList } from './ChatMessage';
import { ChatInput } from './ChatInput';

export const RagChat = () => {
  const token = useSelector((state) => state.auth.token);
  const locale = useSelector((state) => state.preferences.locale);
  const [question, setQuestion] = useState('');
  const [sessions, setSessions] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [booting, setBooting] = useState(true);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState(null);
  const bottomRef = useRef(null);

  const scrollToBottom = () => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const selectSession = async (id) => {
    setActiveId(id);
    setError(null);
    try {
      const data = await getRagSession(token, locale, id);
      // The API returns turns (question + answer), not role-tagged messages.
      setMessages(turnsToMessages(data.turns));
    } catch (err) {
      setError(requestErrorMessage(err, 'Failed to load session'));
    }
  };

  const startSession = async () => {
    try {
      const session = await createRagSession(token, locale, {});
      setSessions((s) => [session, ...s]);
      setActiveId(session.id);
      setMessages([]);
      return session.id;
    } catch (err) {
      setError(requestErrorMessage(err, 'Failed to create session'));
      return null;
    }
  };

  const newSession = async () => {
    setError(null);
    setQuestion('');
    await startSession();
  };

  const removeSession = async (id) => {
    setError(null);
    try {
      await deleteRagSession(token, locale, id);
      setSessions((s) => s.filter((x) => x.id !== id));
      if (activeId === id) {
        setActiveId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(requestErrorMessage(err, 'Failed to delete session'));
    }
  };

  const bootstrap = async () => {
    try {
      const data = await listRagSessions(token, locale);
      const list = data.sessions || [];
      if (list.length === 0) {
        const session = await createRagSession(token, locale, {});
        setSessions([session]);
        setActiveId(session.id);
        setMessages([]);
      } else {
        setSessions(list);
        await selectSession(list[0].id);
      }
    } catch (err) {
      setError(requestErrorMessage(err, 'Failed to load sessions'));
    } finally {
      setBooting(false);
    }
  };

  useEffect(() => {
    bootstrap();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const send = async (e) => {
    e?.preventDefault();
    const q = question.trim();
    if (!q || loading || !activeId) return;
    if (q.length > RAG_MAX_QUESTION_CHARS) {
      setError(`Question is too long (max ${RAG_MAX_QUESTION_CHARS} characters).`);
      return;
    }
    setError(null);
    setMessages((m) => [...m, { role: 'user', content: q }]);
    setQuestion('');
    setLoading(true);
    setStatus(null);
    const ask = (sessionId) =>
      streamAnswer({ token, locale, sessionId, question: q, setMessages, setError, setStatus });

    let outcome = await ask(activeId);
    if (outcome === 'gone') {
      // This conversation no longer exists for this account: drop it from the
      // list and continue in a new one instead of showing an error.
      setSessions((list) => list.filter((x) => x.id !== activeId));
      const sessionId = await startSession();
      if (sessionId) {
        setMessages([{ role: 'user', content: q }]);
        outcome = await ask(sessionId);
        if (outcome === 'gone') setError('Could not start a chat. Please try again.');
      }
    }
    setLoading(false);
    setStatus(null);
    // Refresh the session title (auto-set from first question) in the sidebar.
    listRagSessions(token, locale)
      .then((d) => setSessions(d.sessions || []))
      .catch(() => {});
  };

  return (
    <div className="w-100 mw8 center pa3">
      <div className="bg-white shadow-1 br2 overflow-hidden flex" style={{ height: '72vh' }}>
        {/* Sidebar — only exposed on /chat development UI */}
        <div className="w5 bg-near-white br b--light-gray flex flex-column">
          <div className="pa3 bb b--light-gray">
            <Button
              className="bg-red white w-100"
              onClick={newSession}
              data-testid="rag-new-session"
            >
              + New chat
            </Button>
          </div>
          <div className="flex-auto overflow-y-auto">
            {sessions.map((s) => (
              <div
                key={s.id}
                className={`pa3 bb b--light-gray pointer ${
                  s.id === activeId ? 'bg-washed-blue' : ''
                }`}
                onClick={() => selectSession(s.id)}
                data-testid="rag-session-item"
              >
                <div className="f6 b truncate">{s.title || 'New chat'}</div>
                <div className="f7 o-50 flex justify-between items-center mt1">
                  <span>{s.turn_count || 0} turns</span>
                  <button
                    className="bn bg-transparent red pointer f7"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeSession(s.id);
                    }}
                  >
                    delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Main chat */}
        <div className="flex-auto flex flex-column">
          <div className="bg-blue-dark white pa3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="f4 ma0">
              <FormattedMessage id="rag.chat.title" defaultMessage="TMBot" />
              <span className="fw4 f6 ml2 o-70">Tasking Manager assistant</span>
            </h2>
          </div>

          <div
            className="pa3 overflow-y-auto flex-auto"
            style={{ background: '#fafafa' }}
            data-testid="rag-messages"
          >
            {booting ? (
              <div className="f6 i o-60 pa2">Loading…</div>
            ) : (
              <ChatMessageList
                messages={messages}
                loading={loading}
                error={error}
                bottomRef={bottomRef}
                status={status}
              />
            )}
            {/* Keep bottomRef for scroll even when booting is done above? ChatMessageList also has one, but we need outer */}
            <div ref={booting ? bottomRef : null} />
          </div>

          <ChatInput
            value={question}
            onChange={setQuestion}
            onSubmit={send}
            loading={loading}
            disabled={!activeId}
            maxChars={RAG_MAX_QUESTION_CHARS}
            testIdInput="rag-input"
            testIdSend="rag-send"
          />
        </div>
      </div>
    </div>
  );
};
