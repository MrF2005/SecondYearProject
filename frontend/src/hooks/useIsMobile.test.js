import { renderHook, act } from '@testing-library/react';
import { useIsMobile } from './useIsMobile';

function mockMatchMedia(matches) {
    const listeners = [];
    const mq = {
        matches,
        addEventListener: (_e, fn) => listeners.push(fn),
        removeEventListener: (_e, fn) => {
            const i = listeners.indexOf(fn);
            if (i !== -1) listeners.splice(i, 1);
        },
        // Helper to simulate a viewport change in tests
        _fire: (newMatches) => listeners.forEach(fn => fn({ matches: newMatches })),
    };
    window.matchMedia = vi.fn().mockReturnValue(mq);
    return mq;
}

describe('useIsMobile', () => {
    it('returns true on a narrow viewport', () => {
        mockMatchMedia(true);
        const { result } = renderHook(() => useIsMobile());
        expect(result.current.isMobile).toBe(true);
    });

    it('returns false on a wide viewport', () => {
        mockMatchMedia(false);
        const { result } = renderHook(() => useIsMobile());
        expect(result.current.isMobile).toBe(false);
    });

    it('updates when the media query fires a change event', () => {
        const mq = mockMatchMedia(false);
        const { result } = renderHook(() => useIsMobile());
        expect(result.current.isMobile).toBe(false);

        act(() => mq._fire(true));
        expect(result.current.isMobile).toBe(true);
    });
});
