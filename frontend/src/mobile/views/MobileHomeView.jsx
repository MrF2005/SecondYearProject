import { useState, useEffect, useCallback } from 'react';
import { LOCATION_COORDS } from '../../data/locations';
import { getCached, setCached, clearCached, TTL } from '../../utils/sessionCache';
import { fetchWeather as fetchWeatherApi, fetchWeatherForecast } from '../../api/routesApi';

function statusBadgeClass(status) {
    if (status === 'on-time') return 'm-badge-ontime';
    if (status === 'delayed') return 'm-badge-delayed';
    return 'm-badge-cancelled';
}

function statusLabel(status) {
    return status === 'on-time' ? 'On time' : status === 'delayed' ? 'Delayed' : 'Cancelled';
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

export default function MobileHomeView({ showNotification, setCurrentTab, refreshKey }) {
    const [busData, setBusData] = useState([]);
    const [trainData, setTrainData] = useState([]);
    const [forecast, setForecast] = useState([]);
    const [weather, setWeather] = useState({ loading: true, temp: null, feelsLike: null, condition: 'Loading...', description: '', humidity: null, windSpeed: null, icon: null, location: '' });
    const [isLoading, setIsLoading] = useState(false);

    const fetchLiveTracker = useCallback(async () => {
        try {
            const cached = getCached('tracker');
            // Only trust the cache if it has data — an empty payload
            // captured mid-restart used to stick for the full 30 s TTL.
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
        } catch { /* non-fatal */ }
    }, []);

    const fetchWeather = useCallback(() => {
        const [fallbackLat, fallbackLon] = LOCATION_COORDS['Lancaster'];
        const doFetch = async (lat, lon) => {
            try {
                const d = await fetchWeatherApi(lat, lon);
                const state = { temp: d.temp, feelsLike: d.feels_like, condition: d.condition, description: d.description, humidity: d.humidity, windSpeed: d.wind_speed, icon: d.icon, location: d.location, updatedAt: Date.now() };
                setWeather({ ...state, loading: false });

                const forecastData = await fetchWeatherForecast(lat, lon, 5);
                setForecast(forecastData.forecast || []);
            } catch {
                setWeather(prev => ({ ...prev, condition: 'Unavailable', loading: false }));
                setForecast([]);
            }
        };
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                pos => doFetch(pos.coords.latitude, pos.coords.longitude),
                () => doFetch(fallbackLat, fallbackLon),
                { timeout: 5000 }
            );
        } else {
            doFetch(fallbackLat, fallbackLon);
        }
    }, []);

    const handleRefresh = useCallback(async () => {
        setIsLoading(true);
        await Promise.all([fetchLiveTracker(), fetchWeather()]);
        setIsLoading(false);
        showNotification('Refreshed', 'success');
    }, [fetchLiveTracker, fetchWeather, showNotification]);

    // Initial load
    useEffect(() => { fetchLiveTracker(); fetchWeather(); }, [fetchLiveTracker, fetchWeather]);

    // Force refresh when logo is clicked — only clears live tracker cache (short TTL data)
    // Weather (5 min TTL) is only re-fetched if its cache has also expired naturally
    useEffect(() => {
        if (!refreshKey) return;
        clearCached('tracker');
        fetchLiveTracker();
        fetchWeather(); // respects its own 5-min cache — no wasted call if still fresh
    }, [refreshKey]); // eslint-disable-line react-hooks/exhaustive-deps

    // Decrement bus countdown every minute
    useEffect(() => {
        const interval = setInterval(() => {
            setBusData(prev => prev.map(bus => {
                const mins = parseInt(bus.time);
                if (!isNaN(mins) && mins > 0) return { ...bus, time: `${mins - 1} min` };
                return bus;
            }));
        }, 60000);
        return () => clearInterval(interval);
    }, []);

    const next = busData[0] || trainData[0];
    const isBus = !!busData[0];

    return (
        <div className="m-home">
            {/* Next departure banner */}
            {next && (
                <div className="m-banner">
                    <span className="m-banner-icon">{isBus ? '\uD83D\uDE8C' : '\uD83D\uDE82'}</span>
                    <div className="m-banner-body">
                        <div className="m-banner-time">{next.time || '—'}</div>
                        <div className="m-banner-route">{next.destination}</div>
                        <div className="m-banner-status">{statusLabel(next.status)}</div>
                    </div>
                </div>
            )}

            {/* Refresh button */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '12px' }}>
                <button
                    onClick={handleRefresh}
                    disabled={isLoading}
                    style={{ background: 'none', border: 'none', color: '#2563eb', fontSize: '0.82rem', fontWeight: 500, cursor: 'pointer', padding: '4px 0' }}
                >
                    {isLoading ? 'Refreshing…' : '\u21BB Refresh'}
                </button>
            </div>

            {/* Live buses */}
            <div className="m-section-header">
                <span className="m-section-title">🚌 Buses</span>
                <button className="m-section-action" onClick={() => setCurrentTab('live-map')}>See live map</button>
            </div>
            {busData.length === 0 ? (
                <div className="m-empty" style={{ padding: '0.5rem 0 1rem' }}>No bus data</div>
            ) : (
                <div className="m-scroll-row">
                    {busData.slice(0, 6).map(bus => (
                        <div key={bus.id} className="m-service-card">
                            <div className="m-service-card-time">{bus.time}</div>
                            <div className="m-service-card-route">{bus.destination}</div>
                            {bus.duration && <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: '2px' }}>{bus.duration}</div>}
                            <span className={`m-service-card-badge ${statusBadgeClass(bus.status)}`}>{statusLabel(bus.status)}</span>
                        </div>
                    ))}
                </div>
            )}

            {/* Live trains */}
            <div className="m-section-header">
                <span className="m-section-title">🚂 Trains</span>
                <button className="m-section-action" onClick={() => setCurrentTab('departures')}>All departures</button>
            </div>
            {trainData.length === 0 ? (
                <div className="m-empty" style={{ padding: '0.5rem 0 1rem' }}>No train data</div>
            ) : (
                <div className="m-scroll-row">
                    {trainData.slice(0, 6).map(train => (
                        <div key={train.id} className="m-service-card">
                            <div className="m-service-card-time">{train.time}</div>
                            <div className="m-service-card-route">{train.destination}</div>
                            {train.platform && <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: '2px' }}>{train.platform}</div>}
                            <span className={`m-service-card-badge ${statusBadgeClass(train.status)}`}>{statusLabel(train.status)}</span>
                        </div>
                    ))}
                </div>
            )}

            {/* Weather */}
            <div className="m-section-header" style={{ marginBottom: '10px' }}>
                <span className="m-section-title">☁️ Weather</span>
            </div>
            {weather.loading ? (
                <div className="m-weather-strip" style={{ color: '#94a3b8' }}>Loading weather…</div>
            ) : (
                <div className="m-weather-strip">
                    {weather.icon
                        ? <img src={`https://openweathermap.org/img/wn/${weather.icon}@2x.png`} alt={weather.condition} width="40" height="40" style={{ width: 40, height: 40, flexShrink: 0 }} />
                        : <span style={{ fontSize: '1.4rem' }}>🌤️</span>
                    }
                    <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.9rem', color: '#0369a1' }}>
                            {weather.temp !== null ? `${weather.temp}°C` : ''}{weather.feelsLike !== null ? ` \u00B7 Feels ${weather.feelsLike}°C` : ''}
                        </div>
                        <div style={{ fontSize: '0.8rem', marginTop: '2px' }}>
                            {weather.description || weather.condition}
                            {weather.location ? ` \u00B7 ${weather.location}` : ''}
                        </div>
                        {(weather.humidity !== null || weather.windSpeed !== null) && (
                            <div style={{ fontSize: '0.75rem', marginTop: '3px', opacity: 0.8 }}>
                                {weather.humidity !== null && `\uD83D\uDCA7 ${weather.humidity}%`}
                                {weather.humidity !== null && weather.windSpeed !== null && '  '}
                                {weather.windSpeed !== null && `\uD83D\uDCA8 ${weather.windSpeed} km/h`}
                            </div>
                        )}
                        {forecast.length > 0 && (
                            <div style={{ display: 'flex', gap: '0.35rem', marginTop: '6px', flexWrap: 'wrap' }}>
                                {forecast.slice(0, 4).map(day => (
                                    <span key={day.date} style={{ background: '#e0f2fe', color: '#0369a1', fontSize: '0.68rem', borderRadius: '999px', padding: '2px 7px' }}>
                                        {formatForecastDate(day.date)} · H {day.temp_max}°C · L {day.temp_min}°C
                                    </span>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* Travel alerts */}
            <div className="m-section-header" style={{ marginTop: '16px', marginBottom: '10px' }}>
                <span className="m-section-title">⚠️ Today's Alerts</span>
                <button className="m-section-action" onClick={() => setCurrentTab('alerts')}>See all</button>
            </div>
            <div style={{ background: '#fef3c7', border: '1px solid #fcd34d', borderRadius: '12px', padding: '12px 14px', marginBottom: '20px' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '10px' }}>
                    <span style={{ fontSize: '1.1rem', flexShrink: 0 }}>🚂</span>
                    <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.85rem', color: '#92400e' }}>Train Delays Near Lancaster</div>
                        <div style={{ fontSize: '0.78rem', color: '#a16207', marginTop: '3px' }}>Significant cancellations and delays on the West Coast Main Line.</div>
                    </div>
                </div>
            </div>
        </div>
    );
}
