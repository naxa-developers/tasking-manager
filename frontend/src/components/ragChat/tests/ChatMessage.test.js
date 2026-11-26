import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ChatMessage, isTrustedLink, restrictLinks } from '../ChatMessage';
import { statusText, turnsToMessages, withMeta } from '../chatState';

describe('chat links', () => {
  it('trusts only OSM/HOT hosts, this site and relative links', () => {
    expect(isTrustedLink('https://tasks.hotosm.org/projects/1', 'tm.local')).toBe(true);
    expect(isTrustedLink('https://wiki.openstreetmap.org/wiki/Tags', 'tm.local')).toBe(true);
    expect(isTrustedLink('/projects/42', 'tm.local')).toBe(true);
    expect(isTrustedLink('https://tm.local/inbox', 'tm.local')).toBe(true);
    expect(isTrustedLink('https://evil.example/login', 'tm.local')).toBe(false);
    expect(isTrustedLink('https://hotosm.org.evil.example/', 'tm.local')).toBe(false);
    expect(isTrustedLink('//evil.example/x', 'tm.local')).toBe(false);
    // eslint-disable-next-line no-script-url -- the point is to reject it
    expect(isTrustedLink('javascript:alert(1)', 'tm.local')).toBe(false);
  });

  it('keeps the text of untrusted links and opens trusted ones safely', () => {
    const html = restrictLinks(
      '<p><a href="https://evil.example">claim prize</a> <a href="https://www.openstreetmap.org">OSM</a></p>',
      'tm.local',
    );
    expect(html).toContain('claim prize');
    expect(html).not.toContain('evil.example');
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
  });
});

describe('chat message extras', () => {
  it('shows each source document once and labels live data', () => {
    render(
      <ChatMessage
        message={{
          role: 'assistant',
          content: 'Answer [1]',
          sources: [
            { kind: 'doc', n: 1, title: 'Validating tasks' },
            { kind: 'doc', n: 2, title: 'Validating tasks' },
            { kind: 'live', title: 'Project 42 live stats' },
          ],
        }}
      />,
    );
    const sources = screen.getByTestId('chat-sources');
    expect(sources.textContent.match(/Validating tasks/g)).toHaveLength(1);
    expect(sources.textContent).toContain('Live Tasking Manager data: Project 42 live stats');
  });

  it('sends a rating for a stored answer and thanks the user', async () => {
    const onRate = jest.fn(() => Promise.resolve());
    const message = { role: 'assistant', content: 'A', turnId: '11', sessionId: '5' };
    render(<ChatMessage message={message} onRate={onRate} />);
    fireEvent.click(screen.getByLabelText('Not helpful'));
    await waitFor(() => expect(screen.getByText('Thanks for the feedback.')).toBeTruthy());
    expect(onRate).toHaveBeenCalledWith(message, 'down');
  });

  it('offers no rating while the answer is still streaming', () => {
    render(
      <ChatMessage
        message={{ role: 'assistant', content: 'A', turnId: '1', sessionId: '5', streaming: true }}
        onRate={jest.fn()}
      />,
    );
    expect(screen.queryByTestId('chat-feedback')).toBeNull();
  });
});

describe('chat state helpers', () => {
  it('describes what the turn is doing', () => {
    expect(statusText({ stage: 'checking_live_data', project_id: 42 })).toBe(
      'Checking project #42…',
    );
    expect(statusText(null)).toBe('Thinking…');
  });

  it('turns stored turns into messages with their ids and sources', () => {
    const messages = turnsToMessages(
      [{ id: '11', question: 'q', answer: 'a', sources: [{ kind: 'live', title: 't' }] }],
      '5',
    );
    expect(messages).toHaveLength(2);
    expect(messages[1]).toMatchObject({ turnId: '11', sessionId: '5', role: 'assistant' });
  });

  it('attaches the stream meta to the last answer', () => {
    const out = withMeta(
      [{ role: 'assistant', content: 'a', streaming: true }],
      { turn_id: '12', sources: [{ kind: 'doc', n: 1, title: 'T' }] },
      '5',
    );
    expect(out[0]).toMatchObject({ streaming: false, turnId: '12', sessionId: '5' });
  });
});
