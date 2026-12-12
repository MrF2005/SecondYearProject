import { useState, useEffect, useCallback } from 'react';
import { LOCATIONS, LOCATION_COORDS } from '../data/locations';
import { useFilterState } from '../hooks/useFilterState';
import { fetchRoutes, fetchWeather as fetchWeatherApi, fetchWeatherForecast } from '../api/routesApi';
import { useStopSuggestions } from '../hooks/useStopSuggestions';
import { transportIcon, filterIcon, transferText, badgeLabel } from '../utils/routeUtils';
import { getCached, setCached, TTL } from '../utils/sessionCache';
import { usePullToRefresh, PTR_THRESHOLD } from '../hooks/usePullToRefresh';
import SearchInput from './SearchInput';
import LiveDataCard from './LiveDataCard';
import Modal from './Modal';
import SkeletonCard from './SkeletonCard';
import translations from '../translations';
import { useAlerts } from '../hooks/useAlerts';
import { severityColor, severityIcon } from '../utils/alertFormatting';


// Transport-themed pull-to-refresh indicator
function PullIndicator({ pullY, phase }) {
    const progress = Math.min(pullY / PTR_THRESHOLD, 1);
    const vehicle = phase === 'refreshing' ? '\uD83D\uDE82' : '\uD83D\uDE8C'; // train when refreshing, bus when pulling
    return (
        <div className="ptr-indicator" style={{ height: pullY }} aria-hidden="true">
            <div className="ptr-track">
                <div className="ptr-track-line" />
                <span className="ptr-vehicle" style={{ left: `${4 + progress * 78}%` }}
                      data-phase={phase}>{vehicle}</span>
            </div>
            <div className="ptr-label">
                {phase === 'refreshing' ? 'Refreshing\u2026' : phase === 'triggered' ? 'Release to refresh' : 'Pull to refresh'}
            </div>
        </div>
    );
}

function formatForecastDate(dateStr) {
    const [year, month, day] = dateStr.split('-').map(Number);
    const date = new Date(year, month - 1, day);
    return new Intl.DateTimeFormat('en-GB', {
        weekday: 'short',
        day: '2-digit',
        month: 'short',
    }).format(date);
}

export default function HomeView({ user, startPoint, setStartPoint, destination, setDestination, setCurrentPage, showNotification }) {
    const liveLocation = user?.live_location || 'Lancaster & Preston';
    const [isRefreshing, setIsRefreshing] = useState(false);
    const [isPlanningLoading, setIsPlanningLoading] = useState(false);
    const [selectedModal, setSelectedModal] = useState(null);
    const [journeyResults, setJourneyResults] = useState(null);
    const [expandedCards, setExpandedCards] = useState({});
    const { activeFilters, toggleFilter } = useFilterState(['bus', 'train']);
    const [busData, setBusData] = useState([]);
    const [trainData, setTrainData] = useState([]);
    const [forecast, setForecast] = useState([]);
    const [weather, setWeather] = useState({ temp: null, feelsLike: null, condition: 'Loading...', description: '', humidity: null, windSpeed: null, icon: null, location: '', updatedAt: null, loading: true });
    const [formErrors, setFormErrors] = useState({ startPoint: '', destination: '' });
    const [language, setLanguage] = useState('en');
    const t = translations[language];
    const { alerts: travelAlerts, isLoading: alertsLoading } = useAlerts();
    const topAlerts = travelAlerts.slice(0, 3);
    const cancelledCount = travelAlerts.filter(a => a.id.startsWith('rail-cancel-')).length;
    const delayedCount = travelAlerts.filter(a => a.id.startsWith('rail-delay-')).length;
    const alertsSubtitle = alertsLoading
        ? 'Loading...'
        : travelAlerts.length === 0
            ? 'No active alerts'
            : `${travelAlerts.length} active \u00B7 ${cancelledCount} cancelled \u00B7 ${delayedCount} delayed`;

    const { suggestions: startSuggestions } = useStopSuggestions(startPoint, { fallback: LOCATIONS });
    const { suggestions: destSuggestions } = useStopSuggestions(destination, { fallback: LOCATIONS });

    const fetchLiveTracker = useCallback(async () => {
        try {
            const cached = getCached('tracker');
            // Only trust the cache if it has data. An empty payload from a
            // mid-restart fetch used to stick for the full 30 s TTL and
            // leave the card reading "No live data available" even after
            // the backend was healthy again.
            if (cached && (cached.buses?.length || cached.trains?.length)) {
                setBusData(cached.buses);
                setTrainData(cached.trains);
                return;
            }

            const res = await fetch('/api/live-tracker');
            if (!res.ok) throw new Error();
            const data = await res.json();
            setBusData(data.buses);
            setTrainData(data.trains);
            if (data.buses?.length || data.trains?.length) {
                setCached('tracker', data, TTL.tracker);
            }
        } catch {
            // silently fail — tracker stays empty if server is unavailable
        }
    }, []);

    const fetchWeather = useCallback(async () => {
        const [fallbackLat, fallbackLon] = LOCATION_COORDS['Lancaster'];
        const [lat, lon] = await new Promise((resolve) => {
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(
                    (pos) => resolve([pos.coords.latitude, pos.coords.longitude]),
                    () => resolve([fallbackLat, fallbackLon]),
                    { timeout: 5000 }
                );
            } else {
                resolve([fallbackLat, fallbackLon]);
            }
        });

        try {
            const d = await fetchWeatherApi(lat, lon);
            const weatherState = {
                temp: d.temp,
                feelsLike: d.feels_like,
                condition: d.condition,
                description: d.description,
                humidity: d.humidity,
                windSpeed: d.wind_speed,
                icon: d.icon,
                location: d.location,
                updatedAt: Date.now(),
            };
            setWeather({ ...weatherState, loading: false });

            const forecastData = await fetchWeatherForecast(lat, lon, 5);
            setForecast(forecastData.forecast || []);
        } catch {
            setWeather(prev => ({ ...prev, condition: 'Unavailable', loading: false }));
            setForecast([]);
        }
    }, []);

    useEffect(() => { fetchLiveTracker(); fetchWeather(); }, [fetchLiveTracker, fetchWeather]);

    useEffect(() => {
        const interval = setInterval(() => {
            if (typeof document !== 'undefined' && document.visibilityState !== 'visible') return;
            setBusData(prev => prev.map(bus => {
                const currentMin = parseInt(bus.time);
                if (!isNaN(currentMin) && currentMin > 0) return { ...bus, time: `${currentMin - 1} min` };
                return bus;
            }));
        }, 60000);
        return () => clearInterval(interval);
    }, []);

    const handleRefresh = useCallback(() => {
        setIsRefreshing(true);
        return Promise.all([fetchLiveTracker(), fetchWeather()]).finally(() => {
            setIsRefreshing(false);
            showNotification('Data refreshed successfully', 'success');
        });
    }, [fetchLiveTracker, fetchWeather, showNotification]);

    const { containerRef: ptrRef, pullY, phase: ptrPhase, onTouchStart, onTouchMove, onTouchEnd } = usePullToRefresh(handleRefresh);

    const handleShareRoute = useCallback(async (e, route) => {
        e.stopPropagation();
        const text = `${startPoint} \u2192 ${destination}\n${route.departure} \u2013 ${route.arrival} (${route.duration})\n${route.price}`;
        if (navigator.share) {
            try { await navigator.share({ title: 'InterLinkNorth Journey', text, url: window.location.href }); }
            catch { /* user cancelled */ }
        } else {
            await navigator.clipboard.writeText(text);
            showNotification('Journey details copied to clipboard', 'success');
        }
    }, [startPoint, destination, showNotification]);

    const handlePlanJourney = useCallback(async () => {
        if (isPlanningLoading) return;
        
        setFormErrors({
            startPoint: !startPoint ? t.errorStartPoint : '',
            destination: !destination ? t.errorDestination : ''
        });
        
        if (!startPoint || !destination) return;
        
        setIsPlanningLoading(true);
        try {
            const results = await fetchRoutes(startPoint, destination, activeFilters);
            setJourneyResults(results);
            setSelectedModal('journey-results');
            showNotification('Journey planned successfully', 'success');
        } catch (err) {
            showNotification('Failed to fetch routes. Is the server running?', 'error');
        } finally {
            setIsPlanningLoading(false);
        }
    }, [startPoint, destination, activeFilters, showNotification]);

    const toggleCard = useCallback((id) => setExpandedCards(prev => ({ ...prev, [id]: !prev[id] })), []);
    const expandBus     = useCallback(() => toggleCard('bus'),     [toggleCard]);
    const expandTrain   = useCallback(() => toggleCard('train'),   [toggleCard]);
    const expandWeather = useCallback(() => toggleCard('weather'), [toggleCard]);
    const expandAlerts  = useCallback(() => toggleCard('alerts'),  [toggleCard]);

    return (
        <div className="map-overlay" ref={ptrRef} onTouchStart={onTouchStart} onTouchMove={onTouchMove} onTouchEnd={onTouchEnd}>
            <PullIndicator pullY={pullY} phase={ptrPhase} />
            <div className="search-box">
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px'}}>
                    <div className="section-title">{'\uD83C\uDFE0'} Home</div>
                    <button
                       onClick={() => setLanguage(language === 'en'? 'es' : 'en')}
                       style={{
                         background: 'none',
                         border: '1px solid #2563eb',
                         borderRadius: '6px',
                         padding: '4px 10px',
                         cursor: 'pointer',
                         color: '#2563eb',
                         fontSize: '13px',
                         fontWeight: '600'
                       }}
                    >
                        {language === 'en' ? '🇬🇧 EN' : '🇪🇸 ES'}
                    </button>
                </div>
                <SearchInput label={t.from} placeholder={t.enterStartingPoint} icon={'\uD83D\uDCCD'} value={startPoint} onChange={(val) =>{setStartPoint(val); if (val) setFormErrors(prev => ({...prev, startPoint: ''}));}} suggestions={startSuggestions} style={formErrors.startPoint ? {borderColor: '#e53e3e'} :{}}
                />
                {formErrors.startPoint && (
                   <p style={{ color: '#e53e3e', fontSize: '13px', marginTop: '-2px', marginLeft: '4px'}}>
                        ⚠ {t.errorStartPoint}
                   </p>
                )}

                <SearchInput 
                    label={t.to}
                    placeholder={t.enterDestination} 
                    icon={'\uD83C\uDFC1'} 
                    value={destination} 
                    onChange={(val) => {
                        setDestination(val); 
                        if (val) setFormErrors(prev => ({ ...prev, destination: ''}));
                    }} 
                    suggestions={destSuggestions}
                    style={formErrors.destination ? { borderColor: '#e53e3e'} :{}}
                />
                    {formErrors.destination && (
                        <p style={{ color: '#e53e3e', fontSize: '13px', marginTop: '-6px', marginLeft: '4px'}}>
                            ⚠ {t.errorDestination}
                         </p>
                    )}
                <div className="filter-options" style={{ marginTop: '8px' }}>
                    {['bus', 'train', 'accessibility'].map((filter) => (
                        <button key={filter} className={`filter-chip ${activeFilters.includes(filter) ? 'active' : ''}`} onClick={() => toggleFilter(filter)}>
                            {filterIcon(filter)} {t[filter] || filter.charAt(0).toUpperCase() + filter.slice(1)}
                        </button>
                    ))}
                </div>
                <div className="accessibility-text" style={{ marginTop: '14px', marginBottom: '8px'}}>{t.accessibleOptions}</div>
                <button className={`plan-btn ${isPlanningLoading ? 'loading' : ''}`} onClick={handlePlanJourney} disabled={isPlanningLoading}>
                    {isPlanningLoading ? (
                    <span style={{display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px'}}>
                       <span style={{
                        width: '16px',
                        height: '16px',
                        border: '2px solid rgba(255,255,255,0.4)',
                        borderTop: '2px solid white',
                        borderRadius: '50%',
                        display: 'inline-block',
                        animation: 'spin 0.8s linear infinite'
                       }} />
                       Planning...
                    </span>
                    ): t.planMyJourney}
                </button>
                    {isPlanningLoading && (
                      <div style={{ marginTop: '16px'}}>
                          {[1, 2, 3].map((i) =>(
                            <div key={i} style={{
                                background: '#f1f5f9',
                                borderRadius: '12px',
                                padding: '16px',
                                marginBottom: '10px',
                                animation: 'pulse 1.5s ease-in-out infinite'
                            }}>
                                <div style={{ height: '14px', backgound: '#e2e8f0', borderRadius: '6px', marginBottom: '10px', width: '60%'}} />
                                <div style={{ height: '12px', backgound: '#e2e8f0', borderRadius: '6px', width: '40%'}} />
                            </div>
                    ))}    
            </div>
        )}
        </div>
            <div className="section-header">
                <h3>Live Updates</h3>
                <button className={`refresh-btn ${isRefreshing ? 'spinning' : ''}`} onClick={handleRefresh}>
                    <span className="refresh-icon">{'\u21BB'}</span> Refresh
                </button>
            </div>

            <LiveDataCard icon={'\uD83D\uDE8C'} title="Live Bus Departures" subtitle={busData.length > 0 ? `${busData.length} service${busData.length !== 1 ? 's' : ''} \u00B7 ${liveLocation}` : 'No live data available'} iconClass="bus" expanded={expandedCards.bus} onExpand={expandBus}>
                {busData.length === 0 ? (
                    <div style={{padding: '1.5rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p style={{marginBottom: '0.25rem'}}>No live bus data available</p>
                        <p style={{fontSize: '0.8rem'}}>Live feeds require connection to the Lancaster University network</p>
                    </div>
                ) : (
                    busData.map(bus => (
                        <div key={bus.id} className="data-item" onClick={() => setSelectedModal({ type: 'bus', data: bus })}>
                            <div>
                                <div className="destination">{bus.destination}</div>
                            </div>
                            <div className="time-info">
                                <span style={{
                                    padding: '0.15rem 0.5rem', borderRadius: '0.25rem', fontWeight: 600, fontSize: '0.85rem',
                                    backgroundColor: bus.status === 'cancelled' ? '#fee2e2' : bus.status === 'delayed' ? '#fef3c7' : '#d1fae5',
                                    color: bus.status === 'cancelled' ? '#991b1b' : bus.status === 'delayed' ? '#92400e' : '#065f46',
                                }}>{bus.time || 'Due'}</span>
                            </div>
                        </div>
                    ))
                )}
            </LiveDataCard>

            <LiveDataCard icon={'\uD83D\uDE82'} title="Live Rail Departures" subtitle={trainData.length > 0 ? `${trainData.length} service${trainData.length !== 1 ? 's' : ''} \u00B7 ${liveLocation}` : 'No live data available'} iconClass="train" expanded={expandedCards.train} onExpand={expandTrain}>
                {trainData.length === 0 ? (
                    <div style={{padding: '1.5rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p style={{marginBottom: '0.25rem'}}>No live rail data available</p>
                        <p style={{fontSize: '0.8rem'}}>Live feeds require connection to the Lancaster University network</p>
                    </div>
                ) : (
                    trainData.map(train => (
                        <div key={train.id}>
                            <div className="data-item" onClick={() => setSelectedModal({ type: 'train', data: train })}>
                                <div>
                                    <div className="destination">{train.destination}</div>
                                    <div style={{fontSize: '0.8rem', color: '#64748b', marginTop: '0.1rem'}}>{train.platform}</div>
                                </div>
                                <div className="time-info">
                                    <span style={{
                                        padding: '0.15rem 0.5rem', borderRadius: '0.25rem', fontWeight: 600, fontSize: '0.85rem',
                                        backgroundColor: train.status === 'cancelled' ? '#fee2e2' : train.status === 'delayed' ? '#fef3c7' : '#d1fae5',
                                        color: train.status === 'cancelled' ? '#991b1b' : train.status === 'delayed' ? '#92400e' : '#065f46',
                                    }}>{train.time || 'Due'}</span>
                                </div>
                            </div>
                        </div>
                    ))
                )}
            </LiveDataCard>

            {weather.loading ? (
                <SkeletonCard lines={3} />
            ) : (
                <LiveDataCard icon={'\u2601\uFE0F'} title="Weather Updates" subtitle={weather.location ? `${weather.location} \u00B7 ${weather.condition}${weather.temp !== null ? ` \u00B7 ${weather.temp}°C` : ''}` : weather.condition} iconClass="weather" expanded={expandedCards.weather} onExpand={expandWeather}>
                    <div className="weather-info">
                        {weather.icon
                            ? <img src={`https://openweathermap.org/img/wn/${weather.icon}@2x.png`} alt={weather.condition} loading="lazy" width="50" height="50" style={{width: '50px', height: '50px'}} />
                            : <div style={{fontSize: '2rem'}}>{'\u2601\uFE0F'}</div>
                        }
                        <div style={{flex: 1}}>
                            {weather.temp !== null ? (
                                <>
                                    <div style={{display: 'flex', alignItems: 'baseline', gap: '0.5rem'}}>
                                        <div className="temperature">{weather.temp}{'\u00B0'}C</div>
                                        <div style={{color: '#94a3b8', fontSize: '0.85rem'}}>Feels like {weather.feelsLike}{'\u00B0'}C</div>
                                    </div>
                                    <div style={{color: '#64748b'}}>{weather.description}</div>
                                    <div style={{display: 'flex', gap: '1rem', fontSize: '0.8rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                        <span>{'\uD83D\uDCA7'} {weather.humidity}%</span>
                                        <span>{'\uD83D\uDCA8'} {weather.windSpeed} km/h</span>
                                    </div>
                                    {forecast.length > 0 && (
                                        <div style={{display: 'flex', gap: '0.5rem', marginTop: '0.5rem', flexWrap: 'wrap'}}>
                                            {forecast.slice(0, 5).map(day => (
                                                <div key={day.date} style={{padding: '0.25rem 0.45rem', borderRadius: '6px', background: '#e0f2fe', color: '#0369a1', fontSize: '0.72rem'}}>
                                                    {formatForecastDate(day.date)} · High {day.temp_max}°C · Low {day.temp_min}°C
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </>
                            ) : (
                                <div style={{color: '#64748b'}}>{weather.condition}</div>
                            )}
                            <div style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>
                                {weather.updatedAt ? `Updated ${Math.round((Date.now() - weather.updatedAt) / 60000)} min ago` : ''}
                            </div>
                        </div>
                    </div>
                </LiveDataCard>
            )}

            <LiveDataCard icon={'\u26A0\uFE0F'} title="Today's Travel Alerts" subtitle={alertsSubtitle} iconClass="alert" expanded={expandedCards.alerts} onExpand={expandAlerts}>
                {alertsLoading ? (
                    <div style={{padding: '1.5rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p>Checking for travel alerts...</p>
                    </div>
                ) : travelAlerts.length === 0 ? (
                    <div style={{padding: '1.5rem', textAlign: 'center', color: '#94a3b8'}}>
                        <p style={{marginBottom: '0.25rem'}}>No travel alerts at this time</p>
                        <p style={{fontSize: '0.8rem'}}>Alerts will appear here when there are disruptions</p>
                    </div>
                ) : (
                    <div style={{display: 'flex', flexDirection: 'column', gap: '0.5rem', padding: '0.25rem 0'}}>
                        {topAlerts.map(alert => (
                            <div key={alert.id} style={{
                                borderLeft: `3px solid ${severityColor(alert.severity)}`,
                                paddingLeft: '0.75rem',
                                paddingTop: '0.25rem',
                                paddingBottom: '0.25rem',
                            }}>
                                <div style={{fontWeight: 600, fontSize: '0.9rem', color: '#1e293b'}}>
                                    {severityIcon(alert.severity)} {alert.title}
                                </div>
                                <div style={{fontSize: '0.8rem', color: '#64748b', marginTop: '0.2rem'}}>
                                    {alert.description}
                                </div>
                            </div>
                        ))}
                        {travelAlerts.length > 3 && (
                            <button
                                type="button"
                                onClick={() => setCurrentPage('alerts')}
                                style={{
                                    fontSize: '0.8rem',
                                    color: '#2563eb',
                                    background: 'none',
                                    border: 'none',
                                    padding: '0.25rem 0',
                                    cursor: 'pointer',
                                    textAlign: 'center',
                                    fontWeight: 500,
                                }}
                            >
                                +{travelAlerts.length - 3} more — see all alerts
                            </button>
                        )}
                    </div>
                )}
            </LiveDataCard>

            {selectedModal === 'journey-results' && (
                <Modal title="Journey Results" onClose={() => setSelectedModal(null)}>
                    <div style={{padding: '1rem 0'}}>
                        <h4 style={{marginBottom: '0.5rem'}}>Route: {startPoint} {'\u2192'} {destination}</h4>
                        {journeyResults && journeyResults.length > 0 ? (
                            journeyResults.map(route => (
                                <div key={route.id} className="data-item" 
                                style={{
                                    marginBottom: '0.75rem', 
                                    flexDirection: 'column', 
                                    alignItems: 'stretch', 
                                    background: 'white',
                                    borderRadius: '12px',
                                    padding: '12px 16px',
                                    boxShadow: '0 2px 8px rgba(0,0,0,0.08)',
                                    border: '1px solid #e2e8f0',
                                    transition: 'box-shadow 0.2s',
                                    cursor: 'pointer'
                                    }}>
                                    <div style={{display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center'}}>
                                        <span style={{fontWeight: 600}}>{route.departure} {'\u2192'} {route.arrival}</span>
                                        <div style={{display: 'flex', alignItems: 'center', gap: '0.5rem'}}>
                                            <span style={{color: '#059669', fontWeight: 600}}>{route.price}</span>
                                            <button className="share-btn" aria-label="Share this route" onClick={(e) => handleShareRoute(e, route)}>{'\uD83D\uDCE4'}</button>
                                        </div>
                                    </div>
                                    <div style={{display: 'flex', gap: '0.75rem', fontSize: '0.85rem', color: '#64748b'}}>
                                        <span>{transportIcon(route.type)} {route.type.charAt(0).toUpperCase() + route.type.slice(1)}</span>
                                        <span>{route.duration}</span>
                                        <span>{transferText(route.transfers)}</span>
                                    </div>
                                    {route.badge && (
                                        <span style={{padding: '0.15rem 0.4rem', borderRadius: '4px', fontSize: '0.7rem', fontWeight: 600, background: route.badge === 'recommended' ? '#d1fae5' : '#dbeafe', color: route.badge === 'recommended' ? '#065f46' : '#1e40af'}}>
                                            {badgeLabel(route.badge)}
                                        </span>
                                    )}
                                </div>
                            ))
                        ) : (
                            <p style={{color: '#64748b'}}>No routes found for this journey.</p>
                        )}
                    </div>
                </Modal>
            )}


            {selectedModal?.type === 'bus' && (
                <Modal title="Bus Details" onClose={() => setSelectedModal(null)}>
                    <div style={{padding: '1rem 0'}}>
                        <h4 style={{marginBottom: '0.5rem'}}>{selectedModal.data.destination}</h4>
                        <div style={{color: '#64748b', marginBottom: '1rem'}}>
                            <div>Departure: {selectedModal.data.time}</div>
                            <div>Duration: {selectedModal.data.duration}</div>
                            <div>Status: <span className={`status-badge ${selectedModal.data.status}`}>{selectedModal.data.status}</span></div>
                        </div>
                        <button className="plan-btn" onClick={() => { setSelectedModal(null); setCurrentPage('live-map'); }}>Track This Bus</button>
                    </div>
                </Modal>
            )}

            {selectedModal?.type === 'train' && (
                <Modal title="Train Details" onClose={() => setSelectedModal(null)}>
                    <div style={{padding: '1rem 0'}}>
                        <h4 style={{marginBottom: '0.5rem'}}>{selectedModal.data.destination}</h4>
                        <div style={{color: '#64748b', marginBottom: '1rem'}}>
                            <div>Departure: {selectedModal.data.time}</div>
                            {selectedModal.data.platform && <div>Platform: {selectedModal.data.platform}</div>}
                            <div>Status: <span className={`status-badge ${selectedModal.data.status}`}>{selectedModal.data.status.replace('-', ' ')}</span></div>
                        </div>
                        <button className="plan-btn" onClick={() => { setSelectedModal(null); setCurrentPage('live-map'); }}>Track This Train</button>
                    </div>
                </Modal>
            )}
        </div>
    );
}
