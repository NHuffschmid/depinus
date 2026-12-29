import React from 'react';
import { render, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';

// ── Mocks ─────────────────────────────────────────────────────────────────────

const mockSetCookie = vi.fn();
const mockCookies: Record<string, string> = {};

vi.mock('react-cookie', () => ({
    useCookies: () => [mockCookies, mockSetCookie],
}));

vi.mock('react-i18next', () => ({
    useTranslation: () => ({ t: (key: string) => key }),
}));

vi.mock('../../components/ColorSelector', () => ({ default: () => null }));
vi.mock('../../components/LanguageSelector', () => ({ default: () => null }));
vi.mock('../../components/CircleOfFifthsSelector', () => ({ default: () => null }));
vi.mock('../../components/KeyLabelToggle', () => ({ default: () => null }));
vi.mock('../../components/MidiOutPortSelector', () => ({ default: () => null }));
vi.mock('../../components/MidiInPortSelector', () => ({ default: () => <span>midi-in</span> }));
vi.mock('../../components/DynamicsController', () => ({ default: () => null }));
vi.mock('../../components/TempoController', () => ({ default: () => <span>tempo</span> }));
vi.mock('../../components/TranspositionController', () => ({ default: () => null }));
vi.mock('../../components/NegativeFeedbackSettings', () => ({ default: () => null }));

import Settings from '../../Pages/Settings';

const renderAt = (url: string) => render(
    <MemoryRouter initialEntries={[url]}>
        <Settings />
    </MemoryRouter>
);

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('Settings', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        delete mockCookies.settingsTab;
    });

    it('switches tabs without unmounting the hidden panels', () => {
        const { getByRole, getByText } = renderAt('/Settings');
        const tempo = getByText('tempo');
        expect(tempo).toBeVisible();
        expect(getByText('midi-in')).not.toBeVisible();

        fireEvent.click(getByRole('tab', { name: 'MIDI' }));

        expect(getByText('midi-in')).toBeVisible();
        expect(getByText('tempo')).toBe(tempo);
        expect(tempo).not.toBeVisible();
        expect(mockSetCookie).toHaveBeenCalledWith('settingsTab', 'midi', { path: '/', maxAge: 31536000 });
    });

    it('prefers the tab from the URL over the remembered one', () => {
        mockCookies.settingsTab = 'practice';
        const { getByRole } = renderAt('/Settings?tab=midi');
        expect(getByRole('tab', { name: 'MIDI' })).toHaveAttribute('aria-selected', 'true');
    });

    it('restores the remembered tab', () => {
        mockCookies.settingsTab = 'practice';
        const { getByRole } = renderAt('/Settings');
        expect(getByRole('tab', { name: 'Practice' })).toHaveAttribute('aria-selected', 'true');
    });

    it('falls back to the playback tab for an unknown tab', () => {
        const { getByRole } = renderAt('/Settings?tab=unknown');
        expect(getByRole('tab', { name: 'Playback' })).toHaveAttribute('aria-selected', 'true');
    });
});
