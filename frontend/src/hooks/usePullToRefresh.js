import { useRef, useState, useCallback } from 'react';

const THRESHOLD = 80; // px of pull distance needed to trigger refresh

export function usePullToRefresh(onRefresh) {
    const [pullY, setPullY] = useState(0);
    const [phase, setPhase] = useState('idle'); // idle | pulling | triggered | refreshing
    const startYRef = useRef(0);
    const phaseRef = useRef('idle');
    const containerRef = useRef(null);

    // Keep phaseRef in sync so touch handlers always see latest phase
    const updatePhase = useCallback((p) => { phaseRef.current = p; setPhase(p); }, []);

    const onTouchStart = useCallback((e) => {
        const el = containerRef.current;
        // Only activate when the container is scrolled to the very top
        if (!el || el.scrollTop > 0) return;
        startYRef.current = e.touches[0].clientY;
        updatePhase('pulling');
    }, [updatePhase]);

    const onTouchMove = useCallback((e) => {
        const p = phaseRef.current;
        if (p !== 'pulling' && p !== 'triggered') return;
        const delta = e.touches[0].clientY - startYRef.current;
        if (delta <= 0) { setPullY(0); updatePhase('idle'); return; }
        // Apply resistance so the indicator doesn't travel too far
        const clamped = Math.min(delta * 0.45, THRESHOLD + 24);
        setPullY(clamped);
        updatePhase(clamped >= THRESHOLD ? 'triggered' : 'pulling');
    }, [updatePhase]);

    const onTouchEnd = useCallback(() => {
        const p = phaseRef.current;
        if (p === 'triggered') {
            updatePhase('refreshing');
            setPullY(THRESHOLD * 0.65); // hold indicator while refreshing
            Promise.resolve(onRefresh()).finally(() => {
                updatePhase('idle');
                setPullY(0);
            });
        } else {
            updatePhase('idle');
            setPullY(0);
        }
    }, [onRefresh, updatePhase]);

    return { containerRef, pullY, phase, onTouchStart, onTouchMove, onTouchEnd };
}

export const PTR_THRESHOLD = THRESHOLD;
