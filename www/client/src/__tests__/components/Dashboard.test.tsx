import React from 'react';
import { render, act, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import Dashboard from '../../components/Dashboard';

const webSocket = {
    sendRecordCommand: vi.fn(),
    sendNegativeFeedbackCommand: vi.fn(),
    sendStopCommand: vi.fn(),
};
let receive: (message: any) => void;

vi.mock('../../custom-hooks/useDepinusWebsocket', () => ({
    default: (options: any) => {
        receive = options.onInfoMessage;
        return webSocket;
    },
}));

vi.mock('../../components/playlist/PlaylistContext', () => ({
    usePlaylistContext: () => ({ forwardable: true, backwardable: true, previousTrack: vi.fn(), nextTrack: vi.fn() }),
}));

const composition = { name: 'Für Elise', composerName: 'Beethoven', duration: 160, playTime: 0 };

const renderDashboard = () => {
    const view = render(<MemoryRouter><Dashboard /></MemoryRouter>);
    act(() => receive({ infoType: 'playState', isRecordable: true, composition }));
    return view;
};

describe('Dashboard with Negative Feedback', () => {
    beforeEach(() => vi.clearAllMocks());

    it('records unless the feature is enabled', () => {
        const { getByRole } = renderDashboard();

        fireEvent.click(getByRole('button', { name: 'Recording' }));

        expect(webSocket.sendRecordCommand).toHaveBeenCalled();
    });

    it('offers practicing the loaded composition and locks all but STOP while active', () => {
        const { getByRole, getAllByRole } = renderDashboard();
        act(() => receive({ infoType: 'settings', negativeFeedbackEnabled: true }));

        fireEvent.click(getByRole('button', { name: 'Negative Feedback' }));
        expect(webSocket.sendNegativeFeedbackCommand).toHaveBeenCalled();

        act(() => receive({
            infoType: 'playState', isNegativeFeedbackActive: true, isStoppable: true, isPlayable: false,
            isRecordable: false,
        }));
        const enabled = getAllByRole('button').filter((button) => !(button as HTMLButtonElement).disabled);
        expect(enabled).toHaveLength(1);
        fireEvent.click(enabled[0]);
        expect(webSocket.sendStopCommand).toHaveBeenCalled();

        expect(getByRole('status')).toHaveTextContent('Searching position...');
        act(() => receive({ infoType: 'playState', isSynchronized: true }));
        expect(getByRole('status')).toHaveTextContent('Synchronized');
    });
});
