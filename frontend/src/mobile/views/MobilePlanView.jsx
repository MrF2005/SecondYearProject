import { useState, useCallback } from 'react';
import { LOCATIONS } from '../../data/locations';
import { fetchRoutes } from '../../api/routesApi';

const MODE_TABS = [
    { id: 'bus',   icon: '🚌', label: 'Bus' },
    { id: 'train', icon: '🚂', label: 'Train' },
];

function LocationField({ placeholder, value, onChange }) {
    const [showSugg, setShowSugg] = useState(false);
    const suggestions = value
        ? LOCATIONS.filter(l => l.toLowerCase().includes(value.toLowerCase()) && l !== value).slice(0, 5)
        : [];

    return (
        <div style={{ flex: 1, position: 'relative', minWidth: 0 }}>
            <input
                className="m-dir-input"
                type="text"
                placeholder={placeholder}
                value={value}
                onChange={e => { onChange(e.target.value); setShowSugg(true); }}
                onFocus={() => setShowSugg(true)}
                onBlur={() => setTimeout(() => setShowSugg(false), 150)}
            />
            {showSugg && suggestions.length > 0 && (
                <div className="m-dir-suggestions">
                    {suggestions.map(s => (
                        <button
                            key={s}
                            className="m-dir-suggestion-item"
                            onMouseDown={() => { onChange(s); setShowSugg(false); }}
                        >
                            📍 {s}
                        </button>
                    ))}
                </div>
            )}
        </div>
    );
}

export default function MobilePlanView({ showNotification }) {
    const [from, setFrom] = useState('');
    const [to, setTo] = useState('');
    const [modes, setModes] = useState(['bus', 'train']);
    const [leaveNow, setLeaveNow] = useState(true);
    const [date, setDate] = useState('');
    const [time, setTime] = useState('');
    const [results, setResults] = useState(null);
    const [isLoading, setIsLoading] = useState(false);

    const toggleMode = (id) => {
        setModes(prev =>
            prev.includes(id)
                ? prev.length > 1 ? prev.filter(m => m !== id) : prev
                : [...prev, id]
        );
    };

    const handleSwap = () => {
        setFrom(to);
        setTo(from);
        setResults(null);
    };

    const handleSearch = useCallback(async () => {
        if (!from.trim() || !to.trim()) {
            showNotification('Enter both a start and destination', 'error');
            return;
        }
        setIsLoading(true);
        setResults(null);
        try {
            const data = await fetchRoutes(from, to, modes);
            setResults(data);
        } catch {
            showNotification('Failed to fetch routes. Is the server running?', 'error');
            setResults([]);
        } finally {
            setIsLoading(false);
        }
    }, [from, to, modes, showNotification]);

    const handleShare = useCallback(async (route) => {
        const text = `${from} → ${to}\n${route.departure} – ${route.arrival} (${route.duration})\n${route.price}`;
        if (navigator.share) {
            try { await navigator.share({ title: 'InterLinkNorth Journey', text, url: window.location.href }); }
            catch { /* cancelled */ }
        } else {
            await navigator.clipboard.writeText(text);
            showNotification('Copied to clipboard', 'success');
        }
    }, [from, to, showNotification]);

    const canSearch = from.trim() && to.trim();

    return (
        <div className="m-plan-v2">

            {/* ── From / To card ── */}
            <div className="m-dir-card">
                <div className="m-dir-row">
                    <span className="m-dir-dot m-dir-dot--from" aria-hidden="true" />
                    <LocationField placeholder="From" value={from} onChange={v => { setFrom(v); setResults(null); }} />
                    {from && (
                        <button className="m-dir-clear" onClick={() => { setFrom(''); setResults(null); }} aria-label="Clear from">✕</button>
                    )}
                </div>

                <div className="m-dir-divider">
                    <div className="m-dir-line" />
                    <button className="m-dir-swap" onClick={handleSwap} aria-label="Swap locations">⇅</button>
                    <div className="m-dir-line" />
                </div>

                <div className="m-dir-row">
                    <span className="m-dir-dot m-dir-dot--to" aria-hidden="true" />
                    <LocationField placeholder="To" value={to} onChange={v => { setTo(v); setResults(null); }} />
                    {to && (
                        <button className="m-dir-clear" onClick={() => { setTo(''); setResults(null); }} aria-label="Clear to">✕</button>
                    )}
                </div>
            </div>

            {/* ── Mode + time row ── */}
            <div className="m-dir-options">
                <div className="m-dir-mode-tabs">
                    {MODE_TABS.map(m => (
                        <button
                            key={m.id}
                            className={`m-dir-mode-tab${modes.includes(m.id) ? ' active' : ''}`}
                            onClick={() => toggleMode(m.id)}
                            aria-pressed={modes.includes(m.id)}
                        >
                            {m.icon} {m.label}
                        </button>
                    ))}
                </div>
                <button
                    className={`m-dir-time-btn${leaveNow ? '' : ' scheduled'}`}
                    onClick={() => setLeaveNow(p => !p)}
                >
                    {leaveNow ? '🕐 Now' : '📅 Scheduled'}
                </button>
            </div>

            {/* Scheduled date/time pickers */}
            {!leaveNow && (
                <div className="m-dir-datetime">
                    <input
                        className="m-dir-datetime-input"
                        type="date"
                        value={date}
                        onChange={e => setDate(e.target.value)}
                    />
                    <input
                        className="m-dir-datetime-input"
                        type="time"
                        value={time}
                        onChange={e => setTime(e.target.value)}
                    />
                </div>
            )}

            {/* ── Search button ── */}
            <button
                className="m-dir-search-btn"
                disabled={!canSearch || isLoading}
                onClick={handleSearch}
            >
                {isLoading ? 'Searching…' : 'Search routes'}
            </button>

            {/* ── Results ── */}
            {isLoading && (
                <div className="m-spinner" style={{ marginTop: '16px' }}>⏳ Finding routes…</div>
            )}

            {!isLoading && results !== null && results.length === 0 && (
                <div className="m-empty" style={{ marginTop: '8px' }}>No routes found. Try different locations.</div>
            )}

            {!isLoading && results && results.length > 0 && (
                <div className="m-dir-results">
                    <div className="m-dir-results-label">{from} → {to}</div>
                    {results.map((route, i) => {
                        const isBus = !route.type || route.type.toLowerCase().includes('bus');
                        return (
                            <div
                                key={i}
                                className="m-dir-route-card"
                                style={{ borderLeftColor: isBus ? '#2563eb' : '#dc2626' }}
                            >
                                <div className="m-dir-route-top">
                                    <div className="m-dir-route-times">
                                        {route.departure}
                                        <span className="m-dir-route-arrow"> → </span>
                                        {route.arrival}
                                    </div>
                                    <div className="m-dir-route-price">{route.price}</div>
                                </div>
                                <div className="m-dir-route-meta">
                                    <span>{route.duration}</span>
                                    <span className="m-dir-sep">·</span>
                                    <span>{route.changes === 0 ? 'Direct' : `${route.changes} change${route.changes > 1 ? 's' : ''}`}</span>
                                    {route.type && (
                                        <><span className="m-dir-sep">·</span><span>{route.type}</span></>
                                    )}
                                </div>
                                <button
                                    className="m-dir-share-btn"
                                    onClick={() => handleShare(route)}
                                    aria-label="Share route"
                                >
                                    Share ↑
                                </button>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
