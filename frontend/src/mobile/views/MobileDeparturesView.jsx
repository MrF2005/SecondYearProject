import { useState, useEffect, useCallback } from 'react';
import { LOCATIONS } from '../../data/locations';
import { useFilterState } from '../../hooks/useFilterState';
import { getCached, setCached, TTL } from '../../utils/sessionCache';

const TRANSPORT_ICON = { bus: '\uD83D\uDE8C', train: '\uD83D\uDE82' };

function transportIcon(type) {
    return TRANSPORT_ICON[type] || '\uD83D\uDE8C';
}

export default function MobileDeparturesView({ showNotification }) {
    const [location, setLocation] = useState('Lancaster');
    const [inputValue, setInputValue] = useState('Lancaster');
    const [showSuggestions, setShowSuggestions] = useState(false);
    const { activeFilters, toggleFilter } = useFilterState(['bus', 'train']);
    const [departures, setDepartures] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [fetchError, setFetchError] = useState(null);

    const fetchDepartures = useCallback(async (loc, filters) => {
        setIsLoading(true);
        setFetchError(null);
        try {
            const types = filters.filter(f => f !== 'accessibility').join(',');
            const params = new URLSearchParams({ location: loc, types });
            const cacheKey = `departures:${params}`;
            const cached = getCached(cacheKey);
            if (cached) {
                setDepartures(cached);
                return;
            }
            const res = await fetch(`/api/departures?${params}`);
            if (!res.ok) throw new Error('Failed');
            const data = await res.json();
            setCached(cacheKey, data, TTL.departures);
            setDepartures(data);
        } catch {
            setFetchError('Could not load departures. Is the server running?');
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => { fetchDepartures(location, activeFilters); }, [location, activeFilters, fetchDepartures]);

    const suggestions = LOCATIONS.filter(l =>
        l.toLowerCase().includes(inputValue.toLowerCase()) && l !== location
    );

    const handleSelectSuggestion = (loc) => {
        setLocation(loc);
        setInputValue(loc);
        setShowSuggestions(false);
    };

    return (
        <div className="m-departures">
            {/* Sticky search bar */}
            <div className="m-dep-search">
                <div className="m-dep-search-inner">
                    <span>&#x1F4CD;</span>
                    <input
                        type="text"
                        value={inputValue}
                        onChange={e => { setInputValue(e.target.value); setShowSuggestions(true); }}
                        onFocus={() => setShowSuggestions(true)}
                        onBlur={() => setTimeout(() => setShowSuggestions(false), 150)}
                        placeholder="Stop or station"
                        aria-label="Stop or station"
                    />
                    {inputValue && (
                        <button
                            onClick={() => { setInputValue(''); setShowSuggestions(false); }}
                            style={{ background: 'none', border: 'none', color: '#94a3b8', cursor: 'pointer', fontSize: '1rem', padding: '0 2px' }}
                            aria-label="Clear"
                        >
                            &times;
                        </button>
                    )}
                </div>
                {showSuggestions && suggestions.length > 0 && (
                    <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: '10px', marginTop: '6px', overflow: 'hidden', boxShadow: '0 4px 16px rgba(0,0,0,0.1)' }}>
                        {suggestions.slice(0, 5).map(s => (
                            <button
                                key={s}
                                onMouseDown={() => handleSelectSuggestion(s)}
                                style={{ display: 'block', width: '100%', padding: '10px 14px', border: 'none', background: 'none', textAlign: 'left', fontSize: '0.88rem', color: '#1e293b', cursor: 'pointer', borderBottom: '0.5px solid #f1f5f9' }}
                            >
                                &#x1F4CD; {s}
                            </button>
                        ))}
                    </div>
                )}
            </div>

            {/* Filter chips */}
            <div className="m-filter-scroll">
                {['bus', 'train', 'accessibility'].map(f => (
                    <button
                        key={f}
                        className={`m-filter-chip${activeFilters.includes(f) ? ' active' : ''}`}
                        onClick={() => toggleFilter(f)}
                    >
                        {f === 'bus' ? '\uD83D\uDE8C' : f === 'train' ? '\uD83D\uDE82' : '\u267F'}{' '}
                        {f.charAt(0).toUpperCase() + f.slice(1)}
                    </button>
                ))}
            </div>

            {/* Departure list */}
            {isLoading ? (
                <div className="m-spinner">⏳ Loading departures…</div>
            ) : fetchError ? (
                <div className="m-error">⚠️ {fetchError}</div>
            ) : departures.length === 0 ? (
                <div className="m-empty">
                    <span style={{ fontSize: '2rem', display: 'block', marginBottom: '0.5rem' }}>🚏</span>
                    No departures found. Try a different location or filter.
                </div>
            ) : (
                <div className="m-dep-list" aria-live="polite" aria-atomic="false">
                    {departures.map(dep => {
                        const primaryTime = dep.scheduled || dep.expected || '';
                        const showExpected = dep.status === 'delayed' && dep.scheduled && dep.expected && dep.scheduled !== dep.expected;
                        const statusLabel = ({
                            'on-time': 'On time',
                            'delayed': 'Delayed',
                            'cancelled': 'Cancelled',
                            'no-progress': 'Stopped',
                            'off-route': 'Off route',
                        })[dep.status] || dep.status || 'Unknown';
                        return (
                            <div key={dep.id} className="m-dep-card">
                                <div className="m-dep-time">
                                    <div className="m-dep-time-scheduled">{primaryTime}</div>
                                    {showExpected && (
                                        <div className="m-dep-time-expected">{dep.expected}</div>
                                    )}
                                </div>
                                <div className="m-dep-body">
                                    <div className="m-dep-destination">{dep.destination}</div>
                                    <div className="m-dep-service">
                                        {transportIcon(dep.type)} {dep.service}
                                        {dep.platform ? ` \u00B7 Plat. ${dep.platform}` : ''}
                                    </div>
                                </div>
                                <div className="m-dep-right">
                                    <span className={`m-status-pill ${dep.status}`}>
                                        {statusLabel}
                                        {dep.delayMins ? ` · ${dep.delayMins > 0 ? '+' : ''}${dep.delayMins}m` : ''}
                                    </span>
                                    {dep.duration && <div className="m-dep-duration">{dep.duration}</div>}
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
