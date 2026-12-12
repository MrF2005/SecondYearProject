import { useState, useEffect, useCallback, useRef } from 'react';
import { LOCATIONS, LOCATION_TO_CRS } from '../data/locations';
import { useFilterState } from '../hooks/useFilterState';
import { filterIcon } from '../utils/routeUtils';
import { getCached, setCached, TTL } from '../utils/sessionCache';
import { useStopSuggestions } from '../hooks/useStopSuggestions';
import SearchInput from './SearchInput';
import DeparturesBackdrop from './DeparturesBackdrop';

export default function DeparturesBoardView() {
    const [location, setLocation] = useState('Lancaster');
    const [viewMode, setViewMode] = useState('static'); // 'static' or 'live'
    const [selectedType, setSelectedType] = useState('bus'); // 'bus' or 'rail'
    const { activeFilters, toggleFilter } = useFilterState(['bus', 'train']);
    const [isRefreshing, setIsRefreshing] = useState(false);
    const [lastUpdated, setLastUpdated] = useState(new Date());
    const [departures, setDepartures] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [fetchError, setFetchError] = useState(null);
    const [liveData, setLiveData] = useState(null);
    const [autoRefresh, setAutoRefresh] = useState(true);
    const abortRef = useRef(null);

    const { suggestions, loading: searchLoading } = useStopSuggestions(location, { fallback: LOCATIONS });

    const fetchDepartures = useCallback(async (loc, filters) => {
        if (abortRef.current) {
            abortRef.current.abort();
        }
        const controller = new AbortController();
        abortRef.current = controller;
        const { signal } = controller;

        setIsLoading(true);
        setFetchError(null);
        try {
            const types = filters.filter(f => f !== 'accessibility').join(',');
            const params = new URLSearchParams({ location: loc, types });
            const cacheKey = `departures:${params}`;

            const cached = getCached(cacheKey);
            if (cached && viewMode === 'static') {
                if (signal.aborted) return;
                setDepartures(cached);
                setLastUpdated(new Date());
                return;
            }

            const res = await fetch(`/api/departures?${params}`, { signal });
            if (!res.ok) throw new Error('Failed to fetch departures');
            const data = await res.json();
            if (signal.aborted) return;
            setCached(cacheKey, data, TTL.departures);
            setDepartures(data);
            setLastUpdated(new Date());
        } catch (err) {
            if (err.name === 'AbortError') return;
            setFetchError('Could not load departures. Is the server running?');
        } finally {
            if (!signal.aborted) {
                setIsLoading(false);
            }
        }
    }, [viewMode]);

    useEffect(() => {
        return () => {
            if (abortRef.current) {
                abortRef.current.abort();
            }
        };
    }, []);

    const fetchLiveData = useCallback(async () => {
        if (abortRef.current) {
            abortRef.current.abort();
        }
        const controller = new AbortController();
        abortRef.current = controller;
        const { signal } = controller;

        try {
            let endpoint = '';
            if (selectedType === 'bus') {
                endpoint = `/api/bus/live/${encodeURIComponent(location)}`;
            } else if (selectedType === 'rail') {
                const crs = LOCATION_TO_CRS[(location || '').toLowerCase().trim()] || 'LAN';
                endpoint = `/api/rail/departures/${crs}`;
            }

            const res = await fetch(endpoint, { signal });
            if (signal.aborted) return;
            if (!res.ok) throw new Error('Failed to fetch live data');
            const data = await res.json();
            if (signal.aborted) return;
            setLiveData(data);
            setLastUpdated(new Date());
        } catch (err) {
            if (err.name === 'AbortError') return;
            console.error('Live data error:', err);
        }
    }, [selectedType, location]);

    // Set up auto-refresh for live mode
    useEffect(() => {
        if (!autoRefresh || viewMode !== 'live') return;
        
        const interval = setInterval(() => {
            fetchLiveData();
        }, 15000); // Refresh every 15 seconds

        return () => clearInterval(interval);
    }, [autoRefresh, viewMode, fetchLiveData]);

    // Initial fetch
    useEffect(() => {
        if (viewMode === 'live') {
            fetchLiveData();
        } else {
            fetchDepartures(location, activeFilters);
        }
    }, [location, activeFilters, fetchDepartures, fetchLiveData, viewMode]);

    const handleRefresh = () => {
        setIsRefreshing(true);
        if (viewMode === 'live') {
            fetchLiveData().finally(() => setIsRefreshing(false));
        } else {
            fetchDepartures(location, activeFilters).finally(() => setIsRefreshing(false));
        }
    };

    const formatLastUpdated = () => {
        const diffMins = Math.floor((new Date() - lastUpdated) / 60000);
        return diffMins === 0 ? 'just now' : `${diffMins} min ago`;
    };

    const getStatusColor = (status) => {
        switch (status) {
            case 'on-time':
            case 'approaching':
                return '#10b981';
            case 'delayed':
                return '#f59e0b';
            case 'cancelled':
                return '#ef4444';
            case 'no-progress':
                return '#6366f1';
            case 'off-route':
                return '#a855f7';
            default:
                return '#64748b';
        }
    };

    const getStatusIcon = (status) => {
        switch (status) {
            case 'on-time': return '✓';
            case 'approaching': return '→';
            case 'delayed': return '⚠';
            case 'cancelled': return '✕';
            case 'no-progress': return '⏸';
            case 'off-route': return '⤭';
            default: return '?';
        }
    };

    const getStatusLabel = (status) => {
        switch (status) {
            case 'on-time': return 'On time';
            case 'approaching': return 'Approaching';
            case 'delayed': return 'Delayed';
            case 'cancelled': return 'Cancelled';
            case 'no-progress': return 'Stopped';
            case 'off-route': return 'Off route';
            default: return status || 'Unknown';
        }
    };

    const renderLiveData = () => {
        if (!liveData) return null;

        const items = liveData.departures || [];
        const stopName = liveData?.stop?.name || location;
        const stopLocality = liveData?.stop?.locality;
        const liveLabel = selectedType === 'bus' ? ` at ${stopName}` : '';

        return (
            <>
                <div className="departures-board-header">
                    <div>
                        <span style={{fontWeight: 600, color: '#1e293b'}}>
                            🔴 Live {selectedType === 'bus' ? 'Bus' : 'Train'} Tracking{liveLabel}
                        </span>
                        <span style={{fontSize: '0.8rem', color: '#64748b', marginLeft: '0.75rem'}}>Updated {formatLastUpdated()}</span>
                        {stopLocality && stopLocality !== stopName && (
                            <span style={{fontSize: '0.8rem', color: '#94a3b8', marginLeft: '0.5rem'}}>{stopLocality}</span>
                        )}
                    </div>
                    <span style={{fontSize: '0.85rem', color: '#64748b'}}>{items.length} service{items.length !== 1 ? 's' : ''}</span>
                </div>

                {items.length === 0 ? (
                    <div style={{padding: '2rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p style={{marginBottom: '0.25rem'}}>No live {selectedType === 'bus' ? 'bus' : 'train'} data available{selectedType === 'bus' ? ` at ${stopName}` : ''}</p>
                        <p style={{fontSize: '0.8rem'}}>Live feeds require connection to the Lancaster University network</p>
                    </div>
                ) : (
                <div style={{padding: '1rem'}}>
                    {items.map((item, idx) => (
                        <div key={idx} style={{
                            borderLeft: `4px solid ${getStatusColor(item.status)}`,
                            padding: '1rem',
                            marginBottom: '0.75rem',
                            backgroundColor: '#f8fafc',
                            borderRadius: '0.375rem',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center'
                        }}>
                            <div style={{flex: 1}}>
                                <div style={{fontWeight: 600, color: '#1e293b'}}>
                                    {selectedType === 'bus' ? `Bus ${item.route}` : item.destination}
                                </div>
                                <div style={{fontSize: '0.875rem', color: '#64748b', marginTop: '0.25rem'}}>
                                    {selectedType === 'bus' ? item.destination : item.operator}
                                </div>
                                {selectedType === 'bus' && item.distance_m !== undefined && (
                                    <div style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                        📍 {(item.distance_m / 1000).toFixed(1)} km from {stopName}
                                    </div>
                                )}
                                {item.gps_position && (
                                    <div style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                        📍 {item.gps_position.lat.toFixed(3)}, {item.gps_position.lon.toFixed(3)}
                                    </div>
                                )}
                                {selectedType === 'bus' && item.occupancy && (
                                    <div style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                        Occupancy: {item.occupancy}
                                    </div>
                                )}
                            </div>
                            <div style={{textAlign: 'right'}}>
                                <div style={{fontSize: '1.25rem', fontWeight: 600, color: '#1e293b'}}>
                                    {item.expected || item.expected_time}
                                </div>
                                <div style={{
                                    fontSize: '0.75rem',
                                    padding: '0.25rem 0.5rem',
                                    borderRadius: '0.25rem',
                                    backgroundColor: getStatusColor(item.status),
                                    color: '#fff',
                                    marginTop: '0.25rem',
                                    display: 'inline-block'
                                }}>
                                    {getStatusIcon(item.status)} {item.status}
                                </div>
                                {item.delay_mins !== 0 && item.delay_mins !== undefined && (
                                    <div style={{fontSize: '0.75rem', color: '#64748b', marginTop: '0.25rem'}}>
                                        {item.delay_mins > 0 ? '⏱ +' : '⏱ '}{item.delay_mins} min
                                    </div>
                                )}
                                {selectedType === 'bus' && item.duration && (
                                    <div style={{fontSize: '0.75rem', color: '#64748b', marginTop: '0.25rem'}}>
                                        {item.duration}
                                    </div>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
                )}
            </>
        );
    };

    const renderStaticData = () => {
        return (
            <>
                <div className="departures-board-header">
                    <div>
                        <span style={{fontWeight: 600, color: '#1e293b'}}>Departures from {location}</span>
                        <span style={{fontSize: '0.8rem', color: '#64748b', marginLeft: '0.75rem'}}>Updated {formatLastUpdated()}</span>
                    </div>
                    <span style={{fontSize: '0.85rem', color: '#64748b'}}>{departures.length} service{departures.length !== 1 ? 's' : ''}</span>
                </div>

                {departures.length === 0 ? (
                    <div style={{padding: '2rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p style={{marginBottom: '0.25rem'}}>No departures available for {location}</p>
                        <p style={{fontSize: '0.8rem'}}>Live feeds require connection to the Lancaster University network</p>
                    </div>
                ) : (
                    <div style={{padding: '1rem'}}>
                        {departures.map((dep, idx) => {
                            const timeText = dep.expected || dep.scheduled;
                            const pillColor = getStatusColor(dep.status);
                            return (
                                <div key={idx} style={{
                                    padding: '1rem',
                                    marginBottom: '0.75rem',
                                    backgroundColor: '#f8fafc',
                                    borderRadius: '0.375rem',
                                    borderLeft: `4px solid ${pillColor}`
                                }}>
                                    <div style={{fontWeight: 600, color: '#1e293b'}}>{dep.service}</div>
                                    <div style={{fontSize: '0.875rem', color: '#64748b', marginTop: '0.25rem'}}>
                                        to {dep.destination}
                                    </div>
                                    {timeText && (
                                        <div style={{fontSize: '1.25rem', fontWeight: 600, color: '#1e293b', marginTop: '0.5rem'}}>
                                            {timeText}
                                        </div>
                                    )}
                                    {dep.duration && (
                                        <div style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                            {dep.duration}
                                        </div>
                                    )}
                                    <div style={{
                                        display: 'inline-flex',
                                        alignItems: 'center',
                                        gap: '0.35rem',
                                        fontSize: '0.75rem',
                                        padding: '0.25rem 0.65rem',
                                        borderRadius: '9999px',
                                        backgroundColor: pillColor,
                                        color: '#fff',
                                        marginTop: '0.5rem',
                                        fontWeight: 500
                                    }}>
                                        <span>{getStatusIcon(dep.status)}</span>
                                        <span>{getStatusLabel(dep.status)}</span>
                                        {dep.delayMins ? (
                                            <span style={{opacity: 0.85}}>
                                                {dep.delayMins > 0 ? `· +${dep.delayMins} min` : `· ${dep.delayMins} min`}
                                            </span>
                                        ) : null}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </>
        );
    };

    return (
        <div className="content-page" style={{ position: 'relative' }}>
            <DeparturesBackdrop />
            <div className="dep-content">
            <div style={{marginBottom: '1.5rem'}}>
                <h2 style={{fontSize: '1.5rem', fontWeight: 600, color: '#1e293b'}}>{'\uD83D\uDCCB'} Departures Board</h2>
                <p style={{color: '#64748b', marginTop: '0.25rem', fontSize: '0.9rem'}}>View upcoming departures with live tracking</p>
            </div>

            <div className="board-search-box">
                <SearchInput label="Stop / Station" placeholder="Enter stop or station" icon={'\uD83D\uDCCD'} value={location} onChange={setLocation} suggestions={suggestions} />
            </div>

            {/* View Mode Toggle */}
            <div style={{display: 'flex', gap: '0.75rem', marginBottom: '1rem', flexWrap: 'wrap'}}>
                <button onClick={() => setViewMode('static')} style={{
                    padding: '0.5rem 1rem',
                    borderRadius: '0.375rem',
                    border: 'none',
                    backgroundColor: viewMode === 'static' ? '#3b82f6' : '#e2e8f0',
                    color: viewMode === 'static' ? '#fff' : '#1e293b',
                    cursor: 'pointer',
                    fontWeight: 500
                }}>
                    Schedule
                </button>
                <button onClick={() => setViewMode('live')} style={{
                    padding: '0.5rem 1rem',
                    borderRadius: '0.375rem',
                    border: 'none',
                    backgroundColor: viewMode === 'live' ? '#ef4444' : '#e2e8f0',
                    color: viewMode === 'live' ? '#fff' : '#1e293b',
                    cursor: 'pointer',
                    fontWeight: 500
                }}>
                    🔴 Live Tracking
                </button>
            </div>

            {/* Type Filter for Live Mode */}
            {viewMode === 'live' && (
                <div style={{display: 'flex', gap: '0.75rem', marginBottom: '1rem'}}>
                    <button onClick={() => setSelectedType('bus')} style={{
                        padding: '0.5rem 1rem',
                        borderRadius: '0.375rem',
                        border: 'none',
                        backgroundColor: selectedType === 'bus' ? '#10b981' : '#e2e8f0',
                        color: selectedType === 'bus' ? '#fff' : '#1e293b',
                        cursor: 'pointer',
                        fontWeight: 500
                    }}>
                        🚌 Bus
                    </button>
                    <button onClick={() => setSelectedType('rail')} style={{
                        padding: '0.5rem 1rem',
                        borderRadius: '0.375rem',
                        border: 'none',
                        backgroundColor: selectedType === 'rail' ? '#8b5cf6' : '#e2e8f0',
                        color: selectedType === 'rail' ? '#fff' : '#1e293b',
                        cursor: 'pointer',
                        fontWeight: 500
                    }}>
                        🚆 Train
                    </button>
                </div>
            )}

            <div className="board-controls sticky-filters">
                <div className="filter-options" style={{marginBottom: 0}}>
                    {['bus', 'train', 'accessibility'].map(filter => (
                        <button key={filter} className={`filter-chip ${activeFilters.includes(filter) ? 'active' : ''}`} onClick={() => toggleFilter(filter)}>
                            {filterIcon(filter)} {filter.charAt(0).toUpperCase() + filter.slice(1)}
                        </button>
                    ))}
                </div>
                <button className={`refresh-btn ${isRefreshing ? 'spinning' : ''}`} onClick={handleRefresh}>
                    <span className="refresh-icon">{'\u21BB'}</span> Refresh
                </button>
                {viewMode === 'live' && (
                    <button onClick={() => setAutoRefresh(!autoRefresh)} style={{
                        padding: '0.5rem 1rem',
                        borderRadius: '0.375rem',
                        border: 'none',
                        backgroundColor: autoRefresh ? '#10b981' : '#e2e8f0',
                        color: autoRefresh ? '#fff' : '#1e293b',
                        cursor: 'pointer',
                        fontWeight: 500,
                        fontSize: '0.875rem'
                    }}>
                        {autoRefresh ? '⏸' : '▶'} Auto-refresh
                    </button>
                )}
            </div>

            <div className="departures-board" aria-live="polite" aria-atomic="false">
                {isLoading ? (
                    <div style={{padding: '2.5rem', textAlign: 'center', color: '#94a3b8'}}>
                        <div style={{fontSize: '2rem', marginBottom: '0.75rem'}}>{'\u23F3'}</div>
                        <p>Loading {viewMode === 'live' ? 'live data' : 'departures'}...</p>
                    </div>
                ) : fetchError ? (
                    <div style={{padding: '2.5rem', textAlign: 'center', color: '#ef4444'}}>
                        <div style={{fontSize: '2rem', marginBottom: '0.75rem'}}>{'\u26A0\uFE0F'}</div>
                        <p>{fetchError}</p>
                    </div>
                ) : viewMode === 'live' ? (
                    renderLiveData()
                ) : (
                    renderStaticData()
                )}
            </div>
            </div>
        </div>
    );
}
