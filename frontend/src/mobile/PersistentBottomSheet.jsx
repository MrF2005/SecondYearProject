import { useRef, useEffect, useCallback } from 'react';

const SHEET_VH = 92;
const PEEK_PX = 120;
const TOP_BAR_PX = 60; // minimum gap from top to keep the floating bar visible

function getSnapY(snap) {
    const sheetPx = window.innerHeight * SHEET_VH / 100;
    switch (snap) {
        case 'full': return TOP_BAR_PX;
        case 'mid':  return sheetPx - window.innerHeight * 0.5;
        case 'peek': return sheetPx - PEEK_PX;
        default:     return sheetPx - PEEK_PX;
    }
}

const TABS = [
    { id: 'home',       icon: '\uD83C\uDFE0', label: 'Home' },
    { id: 'departures', icon: '\uD83D\uDE8C', label: 'Departs' },
    { id: 'live-map',   icon: '\uD83D\uDCCD', label: 'Live' },
    { id: 'plan',       icon: '\uD83D\uddfa\uFE0F', label: 'Plan' },
    { id: 'alerts',     icon: '\uD83D\uDD14', label: 'Alerts' },
];

export default function PersistentBottomSheet({ snap, onSnapChange, currentTab, onTabChange, children }) {
    const sheetRef = useRef(null);
    const dragBaseRef = useRef(0);
    const startYRef = useRef(0);

    // Animate to the new snap position whenever it changes
    useEffect(() => {
        const el = sheetRef.current;
        if (!el) return;
        el.style.transition = 'transform 0.32s cubic-bezier(0.32, 0.72, 0, 1)';
        el.style.transform = `translateY(${getSnapY(snap)}px)`;
    }, [snap]);

    const onDragStart = useCallback((e) => {
        startYRef.current = e.touches[0].clientY;
        dragBaseRef.current = getSnapY(snap);
        const el = sheetRef.current;
        if (el) el.style.transition = 'none';
    }, [snap]);

    const onDragMove = useCallback((e) => {
        const dy = e.touches[0].clientY - startYRef.current;
        const maxY = getSnapY('peek');
        const newY = Math.max(TOP_BAR_PX, Math.min(maxY, dragBaseRef.current + dy));
        const el = sheetRef.current;
        if (el) el.style.transform = `translateY(${newY}px)`;
    }, []);

    const onDragEnd = useCallback((e) => {
        const dy = e.changedTouches[0].clientY - startYRef.current;
        const currentY = dragBaseRef.current + dy;

        const snapOptions = ['full', 'mid', 'peek'];
        const nearest = snapOptions.reduce((best, s) => {
            return Math.abs(getSnapY(s) - currentY) < Math.abs(getSnapY(best) - currentY) ? s : best;
        }, 'peek');

        onSnapChange(nearest);
    }, [onSnapChange]);

    const handleTabClick = useCallback((tabId) => {
        onTabChange(tabId);
        // Auto-expand when user taps a tab while peeking
        if (snap === 'peek' && tabId !== 'live-map') {
            onSnapChange('mid');
        }
    }, [snap, onTabChange, onSnapChange]);

    return (
        <div
            ref={sheetRef}
            className="persistent-sheet"
            style={{ height: `${SHEET_VH}vh` }}
            role="region"
            aria-label="Navigation panel"
        >
            {/* Drag handle — touch target for dragging the sheet */}
            <div
                className="sheet-handle-area"
                onTouchStart={onDragStart}
                onTouchMove={onDragMove}
                onTouchEnd={onDragEnd}
                aria-hidden="true"
            >
                <div className="sheet-handle" />
            </div>

            {/* Tab row — always visible even at peek */}
            <nav className="sheet-tab-row" role="tablist" aria-label="Main navigation">
                {TABS.map(tab => (
                    <button
                        key={tab.id}
                        role="tab"
                        aria-selected={currentTab === tab.id}
                        aria-current={currentTab === tab.id ? 'page' : undefined}
                        className={`sheet-tab${currentTab === tab.id ? ' sheet-tab--active' : ''}`}
                        onClick={() => handleTabClick(tab.id)}
                    >
                        <span className="sheet-tab-icon" aria-hidden="true">{tab.icon}</span>
                        <span className="sheet-tab-label">{tab.label}</span>
                    </button>
                ))}
            </nav>

            {/* Scrollable content area */}
            <div className="sheet-content" role="tabpanel">
                {children}
            </div>
        </div>
    );
}
