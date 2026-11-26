import React, { useState } from 'react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { statusText } from './chatState';
import './ChatMessage.css';

// Links the assistant may make clickable. Anything else is shown as plain
// text: an answer can repeat a link from a user-written project description,
// and that must not become a one-click phishing link.
const TRUSTED_LINK_HOSTS = [
  'hotosm.org',
  'openstreetmap.org',
  'learnosm.org',
  'ohsome-now.heigit.org',
  'osmcha.org',
];

export function isTrustedLink(href, ownHost = window.location.host) {
  if (!href) return false;
  if (href.startsWith('/') && !href.startsWith('//')) return true; // same site
  if (href.startsWith('#')) return true;
  let url;
  try {
    url = new URL(href);
  } catch (e) {
    return false;
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') return false;
  const host = url.host.toLowerCase();
  if (host === ownHost) return true;
  return TRUSTED_LINK_HOSTS.some((h) => host === h || host.endsWith(`.${h}`));
}

// Unwrap untrusted links (keep their text); open trusted external ones in a
// new tab without giving the target page a handle on this one.
export function restrictLinks(html, ownHost) {
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, 'text/html');
  const root = doc.body.firstChild;
  root.querySelectorAll('a').forEach((a) => {
    const href = a.getAttribute('href') || '';
    if (!isTrustedLink(href, ownHost)) {
      a.replaceWith(doc.createTextNode(a.textContent));
    } else if (/^https?:/i.test(href)) {
      a.setAttribute('target', '_blank');
      a.setAttribute('rel', 'noopener noreferrer');
    }
  });
  return root.innerHTML;
}

export const GREETING =
  'Hi! I am TMBot, your Tasking Manager assistant. Ask me about mapping, validation, project creation, permissions, or task states.';

function normalizeSteps(raw) {
  let display = raw || '';
  // The LLM often emits steps as 4-space-indented lines. With a blank line
  // before them, markdown reads that as a <pre> code block and preserves
  // every blank line literally (the gappy look). These answers are prose, so
  // dedent non-fenced lines; real ``` fences are left untouched.
  const lines = display.split('\n');
  let inFence = false;
  display = lines
    .map((l) => {
      if (/^\s*```/.test(l)) {
        inFence = !inFence;
        return l;
      }
      if (!inFence) {
        return l.replace(/^(?: {4}|\t)/, '').replace(/\s+$/, '');
      }
      return l;
    })
    .join('\n');
  const hasLegacy = display.includes('Step 1:') && display.includes('Step 2:');
  const hasMarkdown = /\n?1\.\s/.test(display) && /\n?2\.\s/.test(display);
  const hasInlineSteps =
    (hasLegacy || hasMarkdown) && !display.includes('\n1.') && !display.includes('\nStep');
  if (hasLegacy || hasMarkdown || hasInlineSteps) {
    if (display.includes('Step 1:')) {
      display = display.replace(/\s*(Step \d+:)/g, '\n$1').trim();
    }
    if (/1\.\s/.test(display)) {
      display = display.replace(/\s+(\d+\.\s)/g, '\n$1');
    }
    display = display.replace(/\n\n+/g, '\n').trim();
    display = display.replace(/([^\n])\n(1\. |Step 1:)/, '$1\n\n$2');
    display = display.replace(/\n{3,}/g, '\n\n');
  }
  // A closing sentence on a bare single newline right after the final list
  // item ("...select a location.\nThis will help you...") would otherwise
  // render glued inside that bullet (breaks:true). Split trailing non-list
  // lines after the last numbered item into their own paragraph.
  const ls = display.split('\n');
  let lastItem = -1;
  ls.forEach((l, i) => {
    if (/^\d+\.\s/.test(l.trim())) {
      lastItem = i;
    }
  });
  if (lastItem >= 0) {
    let k = lastItem + 1;
    while (
      k < ls.length &&
      ls[k].trim() !== '' &&
      !/^\d+\.\s/.test(ls[k].trim()) &&
      !/^([-*•]|Step \d+:)/.test(ls[k].trim())
    ) {
      k += 1;
    }
    if (k > lastItem + 1 && ls[lastItem + 1].trim() !== '') {
      ls.splice(lastItem + 1, 0, '');
      display = ls.join('\n');
    }
  }
  return display;
}

/**
 * Render assistant/user text as sanitized markdown (Option A).
 *
 * The LLM emits `**bold**`, numbered lists and links; the old plain-text path
 * rendered those markers literally. marked.parse handles them; DOMPurify with
 * the default config strips scripts/raw-HTML event handlers (no iframes, no
 * extra tags — unlike the project-description renderer in htmlFromMarkdown.js).
 * The Step/list line-splitting above is kept so single-line "1. ... 2. ..."
 * answers still become real lists.
 */
function renderContent(raw) {
  const normalized = normalizeSteps(raw);
  // breaks:true keeps single newlines as <br> so step-per-line answers don't
  // merge into one paragraph. (Per-call option — does not touch the global
  // marked config used by htmlFromMarkdown.js.)
  const html = DOMPurify.sanitize(marked.parse(normalized || '', { breaks: true }), {
    // No embedded media (markdown images are a trackable-pixel exfil channel)
    // and link schemes limited to http(s)/mailto/tel/#/relative.
    FORBID_TAGS: [
      'img',
      'picture',
      'source',
      'iframe',
      'object',
      'embed',
      'form',
      'input',
      'style',
    ],
    FORBID_ATTR: ['srcset', 'style'],
    ALLOWED_URI_REGEXP: /^(?:https?:|#|\/)/i,
  });
  const safe = restrictLinks(html);
  return (
    <div
      className="rag-markdown"
      // eslint-disable-next-line react/no-danger
      dangerouslySetInnerHTML={{ __html: safe }}
    />
  );
}

function Sources({ sources }) {
  if (!sources || sources.length === 0) return null;
  const docs = [];
  const seen = new Set();
  sources
    .filter((s) => s.kind === 'doc')
    .forEach((s) => {
      if (!seen.has(s.title)) {
        seen.add(s.title);
        docs.push(s);
      }
    });
  const live = sources.filter((s) => s.kind === 'live');
  return (
    <div className="f7 mt2 o-80" data-testid="chat-sources">
      <span className="b">Sources: </span>
      {docs.map((s) => (
        <span key={`d${s.n}`} className="mr2">
          [{s.n}] {s.title}
        </span>
      ))}
      {live.map((s) => (
        <span key={`l${s.title}`} className="mr2">
          Live Tasking Manager data: {s.title}
        </span>
      ))}
    </div>
  );
}

function Feedback({ message, onRate }) {
  const [sent, setSent] = useState(message.feedback || null);
  const [failed, setFailed] = useState(false);
  if (!onRate || !message.turnId || !message.sessionId || message.streaming) return null;
  const rate = async (rating) => {
    setFailed(false);
    try {
      await onRate(message, rating);
      setSent(rating);
    } catch (e) {
      setFailed(true);
    }
  };
  return (
    <div className="f7 mt2 o-70" data-testid="chat-feedback">
      {sent ? (
        <span>Thanks for the feedback.</span>
      ) : (
        <>
          <span className="mr2">Was this helpful?</span>
          <button
            type="button"
            className="bn bg-transparent pointer mr1"
            aria-label="Helpful"
            onClick={() => rate('up')}
          >
            👍
          </button>
          <button
            type="button"
            className="bn bg-transparent pointer"
            aria-label="Not helpful"
            onClick={() => rate('down')}
          >
            👎
          </button>
          {failed && <span className="red ml2">Could not save, try again.</span>}
        </>
      )}
    </div>
  );
}

export const ChatMessage = ({ message, onRate }) => {
  const m = message;
  return (
    <div
      className={`mb3 pa3 br2 ${
        m.role === 'user' ? 'bg-light-blue ml4' : 'bg-white mr4 shadow-1'
      } ${m.isError ? 'bg-washed-red' : ''}`}
      data-testid={m.role === 'user' ? 'chat-message-user' : 'chat-message-assistant'}
    >
      <div className="f7 b ttu tracked mb1 o-60">{m.role === 'user' ? `You` : `TMBot`}</div>
      <div className="f6 lh-copy" style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
        {renderContent(m.content)}
        {m.streaming && <span className="o-60"> ▌</span>}
      </div>
      {m.role === 'assistant' && !m.streaming && <Sources sources={m.sources} />}
      {m.role === 'assistant' && <Feedback message={m} onRate={onRate} />}
    </div>
  );
};

export const ChatMessageList = ({ messages, loading, error, bottomRef, status, onRate }) => {
  const list = messages.length === 0 ? [{ role: 'assistant', content: GREETING }] : messages;
  const last = list[list.length - 1];
  const answering = last && last.role === 'assistant' && last.streaming;
  return (
    <>
      {list.map((m, i) => (
        <ChatMessage key={i} message={m} onRate={onRate} />
      ))}
      {loading && !answering && <div className="f6 i o-60 pa2">{statusText(status)}</div>}
      {error && <div className="f7 red pa2 bg-washed-red br1">{error}</div>}
      <div ref={bottomRef} />
    </>
  );
};
