import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useSelector } from 'react-redux';
import {
  createRagSession,
  getRagSession,
  requestErrorMessage,
  RAG_MAX_QUESTION_CHARS,
} from '../../api/rag';
import { ChatMessageList } from './ChatMessage';
import { streamAnswer, turnsToMessages } from './chatState';
import { ChatInput } from './ChatInput';
import './chatLauncher.scss';

// The floating chat remembers its conversation per account: a shared key let
// a second account in the same browser reuse the first one's conversation,
// which the API rejects with 404.
const STORAGE_PREFIX = 'tm_rag_floating_session_id';

function storageKey(userId) {
  return userId ? `${STORAGE_PREFIX}:${userId}` : null;
}

function getStoredSessionId(userId) {
  const key = storageKey(userId);
  if (!key) return null;
  try {
    localStorage.removeItem(STORAGE_PREFIX); // the old shared key
    return localStorage.getItem(key);
  } catch (e) {
    return null;
  }
}

function setStoredSessionId(userId, id) {
  const key = storageKey(userId);
  if (!key) return;
  try {
    if (id) localStorage.setItem(key, id);
    else localStorage.removeItem(key);
  } catch (e) {}
}

export const ChatLauncher = () => {
  const token = useSelector((state) => state.auth.token);
  const userId = useSelector((state) => state.auth.userDetails?.id);
  const locale = useSelector((state) => state.preferences.locale);

  const [isOpen, setIsOpen] = useState(false);
  const [question, setQuestion] = useState('');
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [booting, setBooting] = useState(false);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState(null);
  const bottomRef = useRef(null);
  const panelRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading, scrollToBottom]);

  // A different account (or a logout) must not keep the previous one's chat.
  useEffect(() => {
    setActiveId(null);
    setMessages([]);
    setError(null);
  }, [userId]);

  const startSession = useCallback(async () => {
    try {
      const session = await createRagSession(token, locale, {});
      setActiveId(session.id);
      setStoredSessionId(userId, session.id);
      setMessages([]);
      return session.id;
    } catch (err) {
      setError(requestErrorMessage(err, 'Could not start a chat'));
      return null;
    }
  }, [token, locale, userId]);

  // Resume the stored conversation; start a new one when there is none or it
  // no longer exists.
  const resume = useCallback(async () => {
    const stored = getStoredSessionId(userId);
    if (stored) {
      try {
        const data = await getRagSession(token, locale, stored);
        setMessages(turnsToMessages(data.turns));
        setActiveId(stored);
        return;
      } catch (err) {
        setStoredSessionId(userId, null);
        if (err?.response?.status !== 404) {
          setError(requestErrorMessage(err, 'Could not load the chat'));
          return;
        }
      }
    }
    await startSession();
  }, [token, locale, userId, startSession]);

  // One automatic attempt per account: a failure (chat disabled, server busy)
  // must not retry in a loop. Sending or "New chat" tries again.
  const resumedFor = useRef(null);
  useEffect(() => {
    if (!isOpen || !userId || activeId || booting || resumedFor.current === userId) return;
    resumedFor.current = userId;
    setBooting(true);
    resume().finally(() => setBooting(false));
  }, [isOpen, userId, activeId, booting, resume]);

  const newChat = async () => {
    setError(null);
    setQuestion('');
    await startSession();
  };

  const send = async (e) => {
    e?.preventDefault();
    const q = question.trim();
    if (!q || loading) return;
    if (q.length > RAG_MAX_QUESTION_CHARS) {
      setError(`Question is too long (max ${RAG_MAX_QUESTION_CHARS} characters).`);
      return;
    }
    setError(null);
    setQuestion('');
    setLoading(true);
    setStatus(null);
    const ask = (sessionId) =>
      streamAnswer({ token, locale, sessionId, question: q, setMessages, setError, setStatus });

    let sessionId = activeId || (await startSession());
    if (sessionId) {
      setMessages((m) => [...m, { role: 'user', content: q }]);
      let outcome = await ask(sessionId);
      if (outcome === 'gone') {
        // The conversation no longer exists for this account: continue in a
        // new one instead of showing an error.
        sessionId = await startSession();
        if (sessionId) {
          setMessages([{ role: 'user', content: q }]);
          outcome = await ask(sessionId);
          if (outcome === 'gone') setError('Could not start a chat. Please try again.');
        }
      }
    }
    setLoading(false);
    setStatus(null);
  };

  // Chat requires login (backend rejects anonymous sessions with 401/404).
  if (!token) return null;

  return (
    <>
      {/* Launcher button */}
      <button
        onClick={() => setIsOpen((v) => !v)}
        className="chat-launcher-button bg-red white bn br-100 shadow-5 pointer flex items-center justify-center"
        aria-label={isOpen ? 'Close chat' : 'Open chat'}
        data-testid="chat-launcher-button"
        style={{
          position: 'fixed',
          bottom: '24px',
          right: '24px',
          width: '56px',
          height: '56px',
          fontSize: '1.6rem',
          zIndex: 999,
        }}
      >
        {isOpen ? '×' : '💬'}
      </button>

      {isOpen && (
        <div
          ref={panelRef}
          className="chat-panel bg-white shadow-5 br2 flex flex-column overflow-hidden"
          data-testid="chat-panel"
          style={{
            position: 'fixed',
            bottom: '90px',
            right: '24px',
            width: '380px',
            height: '520px',
            maxHeight: '70vh',
            zIndex: 998,
            border: '1px solid #e0e0e0',
          }}
        >
          {/* Header */}
          <div className="bg-blue-dark white pa3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <h3 className="f5 ma0">TM Assistant</h3>
              <button
                onClick={newChat}
                className="ml2 ph2 pv1 br1 ba b--white bg-transparent white pointer f7"
                aria-label="New chat"
                data-testid="floating-new-chat"
                title="Start new chat"
                disabled={booting}
              >
                + New chat
              </button>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="bn bg-transparent white pointer f4 ml2"
              aria-label="Close chat panel"
              data-testid="chat-panel-close"
            >
              ×
            </button>
          </div>

          {/* Messages */}
          <div
            className="flex-auto overflow-y-auto pa3"
            style={{ background: '#fafafa' }}
            data-testid="floating-chat-messages"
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
          </div>

          {/* Input */}
          <ChatInput
            value={question}
            onChange={setQuestion}
            onSubmit={send}
            loading={loading}
            disabled={booting || (!activeId && loading)}
            maxChars={RAG_MAX_QUESTION_CHARS}
            testIdInput="floating-chat-input"
            testIdSend="floating-chat-send"
            placeholderId="rag.chat.placeholder"
            defaultPlaceholder="Ask something…"
          />
        </div>
      )}
    </>
  );
};
