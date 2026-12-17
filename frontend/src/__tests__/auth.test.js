import { describe, it, expect, beforeEach, vi } from 'vitest';
import { getToken, setSession, clearSession, detailText, authFetch } from '../auth/auth.js';

describe('auth session', () => {
    beforeEach(() => { localStorage.clear(); window.FLOODX_USER = null; });
    it('stores and clears the session', () => {
        setSession('tok', { id: 'a', name: 'Asha', role: 'user' });
        expect(getToken()).toBe('tok'); expect(window.FLOODX_USER.name).toBe('Asha');
        clearSession();
        expect(getToken()).toBe(''); expect(window.FLOODX_USER).toBeNull();
    });
    it('turns API errors into readable text', () => {
        expect(detailText('Incorrect email or password')).toBe('Incorrect email or password');
        expect(detailText([{ msg: 'Value error, bad thing' }, { msg: 'other' }])).toBe('bad thing; other');
        expect(detailText(undefined)).toBe('');
    });
    it('sends the bearer token with authFetch', async () => {
        setSession('tok', { id: 'a' });
        const f = vi.fn().mockResolvedValue({ status: 200 });
        vi.stubGlobal('fetch', f);
        await authFetch('/api/v1/live/locations');
        expect(f.mock.calls[0][1].headers.Authorization).toBe('Bearer tok');
        vi.unstubAllGlobals();
    });
});
