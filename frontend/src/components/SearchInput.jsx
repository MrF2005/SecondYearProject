import { useState, useEffect, useRef } from 'react';
import { LOCATION_COORDS } from '../data/locations';
import { getHistory, addToHistory, clearHistory } from '../utils/searchHistory';

const DEBOUNCE_MS = 250;

// Return the name of the closest known location to (lat, lon)
function nearestLocation(lat, lon) {
    let best = null, bestDist = Infinity;
    for (const [name, [lLat, lLon]] of Object.entries(LOCATION_COORDS)) {
        const d = (lat - lLat) ** 2 + (lon - lLon) ** 2;
        if (d < bestDist) { bestDist = d; best = name; }
    }
    return best;
}

const hasGeo = typeof navigator !== 'undefined' && 'geolocation' in navigator;

export default function SearchInput({ placeholder, icon, value, onChange, suggestions, label, exclude }) {
    const [showSuggestions, setShowSuggestions] = useState(false);
    const [filteredSuggestions, setFilteredSuggestions] = useState([]);
    const [geoState, setGeoState] = useState('idle'); // 'idle' | 'loading' | 'error'
    const [history, setHistory] = useState([]);
    const wrapperRef = useRef(null);

    // Debounce filtering so it only runs 250ms after the user stops typing
    useEffect(() => {
        if (!suggestions) return;
        const timer = setTimeout(() => {
            let pool = suggestions;
            if (exclude) pool = pool.filter(s => s.toLowerCase() !== exclude.toLowerCase());
            if (value) pool = pool.filter(s => s.toLowerCase().includes(value.toLowerCase()));
            setFilteredSuggestions(pool);
        }, DEBOUNCE_MS);
        return () => clearTimeout(timer);
    }, [value, suggestions, exclude]);

    useEffect(() => {
        const handleClickOutside = (e) => {
            if (wrapperRef.current && !wrapperRef.current.contains(e.target)) setShowSuggestions(false);
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    // Load history when input becomes empty and focused
    useEffect(() => {
        if (showSuggestions && !value) setHistory(getHistory());
    }, [showSuggestions, value]);

    const handleSelect = (name) => {
        addToHistory(name);
        onChange(name);
        setShowSuggestions(false);
    };

    const handleClearHistory = () => {
        clearHistory();
        setHistory([]);
    };

    const handleUseLocation = () => {
        if (geoState === 'loading') return;
        setGeoState('loading');
        navigator.geolocation.getCurrentPosition(
            ({ coords }) => {
                const name = nearestLocation(coords.latitude, coords.longitude);
                onChange(name || '');
                setShowSuggestions(false);
                setGeoState('idle');
            },
            () => {
                setGeoState('error');
                setTimeout(() => setGeoState('idle'), 2000);
            },
            { timeout: 8000 }
        );
    };

    const showHistory = showSuggestions && !value && history.length > 0;
    const showDropdown = showSuggestions && (filteredSuggestions.length > 0 || hasGeo || showHistory);

    return (
        <div className="input-group" ref={wrapperRef}>
            {label && <label className="input-label">{label}</label>}
            <div style={{position: 'relative'}}>
                <span className="input-icon">{icon}</span>
                <input
                    type="text"
                    inputMode="search"
                    autoComplete="off"
                    className="search-input"
                    placeholder={placeholder}
                    value={value}
                    onChange={(e) => onChange(e.target.value)}
                    onFocus={() => setShowSuggestions(true)}
                />
                {value && (
                    <button className="clear-btn" aria-label="Clear input" onClick={() => onChange('')}>{'\u2297'}</button>
                )}
                {showDropdown && (
                    <div className="suggestions-dropdown">
                        {/* Recent searches — shown only when input is empty */}
                        {showHistory && (
                            <>
                                <div className="history-header">
                                    <span>Recent</span>
                                    <button onClick={handleClearHistory} aria-label="Clear search history">Clear</button>
                                </div>
                                {history.map((h, idx) => (
                                    <div key={`h-${idx}`} className="suggestion-item history-item" onClick={() => handleSelect(h)}>
                                        {'\uD83D\uDD52'} {h}
                                    </div>
                                ))}
                            </>
                        )}
                        {hasGeo && (
                            <div
                                className={`suggestion-item geo-option${geoState === 'loading' ? ' geo-loading' : geoState === 'error' ? ' geo-error' : ''}`}
                                role="button"
                                aria-label="Use my current location"
                                onClick={handleUseLocation}
                            >
                                {geoState === 'loading'
                                    ? '\u23F3 Locating\u2026'
                                    : geoState === 'error'
                                        ? '\u26A0\uFE0F Location unavailable'
                                        : '\uD83D\uDCCD Use my location'}
                            </div>
                        )}
                        {filteredSuggestions.map((s, idx) => (
                            <div key={idx} className="suggestion-item" onClick={() => handleSelect(s)}>
                                {'\uD83D\uDCCD'} {s}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
