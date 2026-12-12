import { useState, useEffect, useRef, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { addDefaultMarkers } from '../../utils/mapHelpers';
import { esc } from '../../utils/html';

const STOPS = {
    lancaster: { name: 'Lancaster', lat: 54.0, lon: -2.7 },
    preston:   { name: 'Preston',   lat: 53.76, lon: -2.7 },
    blackpool: { name: 'Blackpool', lat: 53.82, lon: -3.05 },
};

function getStatusColor(status) {
    if (status === 'on-time' || status === 'approaching') return '#10b981';
    if (status === 'delayed') return '#f59e0b';
    if (status === 'cancelled') return '#ef4444';
    return '#3b82f6';
}

export default function MobileLiveMapView({ mapInstance, L, leafletLoaded, defaultMarkersRef, onSnapChange }) {
    const [selectedStop, setSelectedStop] = useState('lancaster');
    const [viewType, setViewType] = useState('bus');
    const [liveData, setLiveData] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [autoRefresh, setAutoRefresh] = useState(true);
    const liveMarkersRef = useRef([]);
    const abortRef = useRef(null);

    const fetchLiveData = useCallback(async () => {
        if (abortRef.current) abortRef.current.abort();
        const controller = new AbortController();
        abortRef.current = controller;
        const { signal } = controller;

        setIsLoading(true);
        try {
            const endpoint = viewType === 'bus'
                ? `/api/bus/live/${encodeURIComponent(selectedStop)}`
                : `/api/rail/departures/LAN`;
            const res = await fetch(endpoint, { signal });
            if (signal.aborted) return;
            if (!res.ok) throw new Error('Failed');
            const data = await res.json();
            if (signal.aborted) return;
            setLiveData(data);
        } catch (err) {
            if (err.name === 'AbortError') return;
            // non-fatal
        } finally {
            if (!signal.aborted) setIsLoading(false);
        }
    }, [selectedStop, viewType]);

    // Abort any in-flight request on unmount.
    useEffect(() => {
        return () => {
            if (abortRef.current) abortRef.current.abort();
        };
    }, []);

    // Fetch data when stop/type changes
    useEffect(() => { fetchLiveData(); }, [fetchLiveData]);

    // Auto-refresh every 20 seconds
    useEffect(() => {
        if (!autoRefresh) return;
        const interval = setInterval(fetchLiveData, 20000);
        return () => clearInterval(interval);
    }, [autoRefresh, fetchLiveData]);

    // Pan map to selected stop
    useEffect(() => {
        if (!mapInstance || !leafletLoaded) return;
        const { lat, lon } = STOPS[selectedStop];
        mapInstance.setView([lat, lon], 13, { animate: true });
    }, [selectedStop, mapInstance, leafletLoaded]);

    // Update vehicle markers on the map
    useEffect(() => {
        if (!mapInstance || !L || !leafletLoaded) return;

        // Remove previous live markers
        liveMarkersRef.current.forEach(m => m.remove());
        liveMarkersRef.current = [];

        // Also remove default markers when live view is active
        defaultMarkersRef.current.forEach(m => m.remove());

        // Add stop marker
        const { lat, lon, name } = STOPS[selectedStop];
        const stopMarker = L.marker([lat, lon])
            .addTo(mapInstance)
            .bindPopup(`<b>${name}</b>`);
        liveMarkersRef.current.push(stopMarker);

        // Add vehicle markers
        (liveData?.departures || []).forEach(service => {
            if (!service.gps_position) return;
            const { lat: sLat, lon: sLon } = service.gps_position;
            const status = (service.status ?? '').toUpperCase();
            const label = viewType === 'bus'
                ? `Bus ${esc(service.route)} \u2192 ${esc(service.destination)}<br>${esc(status)}`
                : `${esc(service.destination)}<br>${esc(status)}`;
            const marker = L.circleMarker([sLat, sLon], {
                radius: 9,
                fillColor: getStatusColor(service.status),
                color: '#fff',
                weight: 2,
                fillOpacity: 0.95,
            }).addTo(mapInstance).bindPopup(label);
            liveMarkersRef.current.push(marker);
        });
    }, [liveData, selectedStop, mapInstance, L, leafletLoaded]);

    // On unmount: restore default markers, remove live markers
    useEffect(() => {
        return () => {
            if (!mapInstance || !L) return;
            liveMarkersRef.current.forEach(m => m.remove());
            liveMarkersRef.current = [];
            // Restore default markers
            if (defaultMarkersRef.current.length === 0) {
                defaultMarkersRef.current = addDefaultMarkers(L, mapInstance);
            }
        };
    }, [mapInstance, L, leafletLoaded]);

    const services = liveData?.departures || [];
    const currentStop = STOPS[selectedStop];
    const liveStopName = liveData?.stop?.name || currentStop.name;

    // Floating controls rendered over the map via a portal
    const floatingControls = createPortal(
        <div className="m-live-map-controls">
            {Object.entries(STOPS).map(([key, stop]) => (
                <button
                    key={key}
                    className={`m-map-pill${selectedStop === key ? ' active' : ''}`}
                    onClick={() => setSelectedStop(key)}
                >
                    {stop.name}
                </button>
            ))}
            <button
                className={`m-map-pill${viewType === 'bus' ? ' active' : ''}`}
                onClick={() => setViewType(viewType === 'bus' ? 'rail' : 'bus')}
            >
                {viewType === 'bus' ? '\uD83D\uDE8C Bus' : '\uD83D\uDE82 Rail'}
            </button>
        </div>,
        document.querySelector('.mobile-shell') || document.body
    );

    return (
        <>
            {floatingControls}

            {/* Sheet content — compact at peek, full list when expanded */}
            <div className="m-live-peek">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div className="m-live-dot" />
                    <span className="m-live-summary">
                        {isLoading
                            ? 'Updating\u2026'
                            : `${services.length} live ${viewType === 'bus' ? 'bus' : 'train'}${services.length !== 1 ? 'es' : ''} \u00B7 ${viewType === 'bus' ? liveStopName : currentStop.name}`
                        }
                    </span>
                </div>
                <button
                    onClick={() => setAutoRefresh(r => !r)}
                    style={{
                        background: autoRefresh ? '#dcfce7' : '#f1f5f9',
                        border: 'none',
                        borderRadius: '20px',
                        padding: '4px 10px',
                        fontSize: '0.72rem',
                        fontWeight: 600,
                        color: autoRefresh ? '#166534' : '#64748b',
                        cursor: 'pointer',
                    }}
                >
                    {autoRefresh ? '\u2714 Auto' : '\u2715 Auto'}
                </button>
            </div>

            {services.length > 0 && (
                <div className="m-live-service-list">
                    {services.slice(0, 8).map((service, idx) => (
                        <div
                            key={idx}
                            className="m-live-card"
                            style={{ borderLeftColor: getStatusColor(service.status) }}
                        >
                            <div className="m-live-card-title">
                                {viewType === 'bus'
                                    ? `Bus ${service.route} \u2192 ${service.destination}`
                                    : `${service.destination} (${service.operator || ''})`
                                }
                            </div>
                            <div className="m-live-card-meta">
                                {service.expected || service.expected_time || service.scheduled || ''}
                                {viewType === 'bus' && service.distance_m !== undefined && (
                                    <span style={{ marginLeft: '6px', color: '#94a3b8' }}>
                                        · {(service.distance_m / 1000).toFixed(1)} km away
                                    </span>
                                )}
                                {service.gps_position && (
                                    <span style={{ marginLeft: '6px', color: '#94a3b8' }}>
                                        \uD83D\uDCCD {service.gps_position.lat.toFixed(2)}, {service.gps_position.lon.toFixed(2)}
                                    </span>
                                )}
                                <span style={{ marginLeft: '6px', color: getStatusColor(service.status), fontWeight: 600 }}>
                                    {(service.status ?? '').toUpperCase()}
                                    {service.delay_mins !== undefined && service.delay_mins !== 0 && (
                                        ` (${service.delay_mins > 0 ? '+' : ''}${service.delay_mins} min)`
                                    )}
                                </span>
                            </div>
                        </div>
                    ))}
                    {services.length > 8 && (
                        <div style={{ textAlign: 'center', padding: '8px', color: '#94a3b8', fontSize: '0.78rem' }}>
                            +{services.length - 8} more
                        </div>
                    )}
                </div>
            )}

            {!isLoading && services.length === 0 && (
                <div className="m-empty">🚏 No live services at {currentStop.name}</div>
            )}
        </>
    );
}
