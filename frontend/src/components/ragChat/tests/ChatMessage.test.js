import React from 'react';
import { render, screen } from '@testing-library/react';
import { ChatMessage, isTrustedLink, restrictLinks } from '../ChatMessage';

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

describe('chat message', () => {
  it('shows only the answer: no sources list and no feedback buttons', () => {
    render(<ChatMessage message={{ role: 'assistant', content: 'Map the task.' }} />);
    expect(screen.getByText('Map the task.')).toBeTruthy();
    expect(screen.queryByText(/Sources/)).toBeNull();
    expect(screen.queryByText(/Was this helpful/)).toBeNull();
  });
});
