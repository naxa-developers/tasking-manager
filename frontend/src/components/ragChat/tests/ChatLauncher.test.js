import React from 'react';
import '@testing-library/jest-dom';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { ReduxIntlProviders } from '../../../utils/testWithIntl';
import { store } from '../../../store';
import { createRagSession, getRagSession } from '../../../api/rag';
import { ChatLauncher } from '../ChatLauncher';
import { errorResponse, sseResponse, SESSION_NOT_FOUND } from './sseMocks';

jest.mock('../../../api/rag', () => ({
  ...jest.requireActual('../../../api/rag'),
  createRagSession: jest.fn(),
  getRagSession: jest.fn(),
}));

const ANSWER = 'data: {"delta": "Select a task and choose Map."}\n\nevent: done\ndata: {}\n\n';

const logIn = (id) =>
  act(() => {
    store.dispatch({ type: 'SET_TOKEN', token: 'token' });
    store.dispatch({ type: 'SET_USER_DETAILS', userDetails: { id, username: `user${id}` } });
  });

const openAndAsk = async (question) => {
  fireEvent.click(screen.getByTestId('chat-launcher-button'));
  const input = await screen.findByTestId('floating-chat-input');
  await waitFor(() => expect(input).not.toBeDisabled());
  fireEvent.change(input, { target: { value: question } });
  fireEvent.click(screen.getByTestId('floating-chat-send'));
};

describe('ChatLauncher', () => {
  const originalFetch = global.fetch;

  beforeEach(() => {
    window.HTMLElement.prototype.scrollIntoView = jest.fn();
    localStorage.clear();
    createRagSession.mockReset();
    getRagSession.mockReset();
  });

  afterEach(() => {
    global.fetch = originalFetch;
  });

  it('continues in a new conversation when the stored one no longer exists', async () => {
    logIn(7);
    // The browser remembers conversation 41 for this account, and it still
    // loads, but the server has lost it by the time the question is sent.
    localStorage.setItem('tm_rag_floating_session_id:7', '41');
    getRagSession.mockResolvedValue({ session: { id: '41' }, turns: [] });
    createRagSession.mockResolvedValue({ id: '42' });
    global.fetch = jest
      .fn()
      .mockImplementationOnce(() => errorResponse(404, SESSION_NOT_FOUND))
      .mockImplementationOnce(() => sseResponse(ANSWER));

    render(
      <ReduxIntlProviders>
        <ChatLauncher />
      </ReduxIntlProviders>,
    );
    await openAndAsk('How do I map a task?');

    expect(await screen.findByText('Select a task and choose Map.')).toBeInTheDocument();
    expect(screen.queryByText(/not found/i)).toBeNull();
    expect(global.fetch.mock.calls[0][0]).toContain('rag/sessions/41/turns');
    expect(global.fetch.mock.calls[1][0]).toContain('rag/sessions/42/turns');
    expect(localStorage.getItem('tm_rag_floating_session_id:7')).toBe('42');
  });

  it("never reuses another account's conversation", async () => {
    localStorage.setItem('tm_rag_floating_session_id:7', '41');
    logIn(8);
    createRagSession.mockResolvedValue({ id: '50' });
    global.fetch = jest.fn(() => sseResponse(ANSWER));

    render(
      <ReduxIntlProviders>
        <ChatLauncher />
      </ReduxIntlProviders>,
    );
    await openAndAsk('How do I map a task?');

    expect(await screen.findByText('Select a task and choose Map.')).toBeInTheDocument();
    expect(getRagSession).not.toHaveBeenCalled();
    expect(global.fetch.mock.calls[0][0]).toContain('rag/sessions/50/turns');
  });
});
