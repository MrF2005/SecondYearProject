import { useState, useEffect, useRef, useCallback, useMemo } from 'react';

// Escape a string for safe insertion into innerHTML contexts (Leaflet popups).
function esc(str) {
    const el = document.createElement('span');
    el.textContent = String(str);
    return el.innerHTML;
}

// Geographic areas for grouping bus services in the sidebar
const BUS_AREAS = [
    { id: 'lancaster',  name: 'Lancaster',        lat: 54.047, lon: -2.801 },
    { id: 'morecambe',  name: 'Morecambe',        lat: 54.071, lon: -2.863 },
    { id: 'carnforth',  name: 'Carnforth',         lat: 54.130, lon: -2.770 },
    { id: 'garstang',   name: 'Garstang',          lat: 53.900, lon: -2.775 },
    { id: 'preston',    name: 'Preston',           lat: 53.759, lon: -2.699 },
    { id: 'blackpool',  name: 'Blackpool',         lat: 53.817, lon: -3.035 },
    { id: 'fleetwood',  name: 'Fleetwood & Fylde', lat: 53.870, lon: -3.010 },
];

function onTimePct(services) {
    if (!services.length) return null;
    const onTime = services.filter(s => s.status === 'on-time' || s.status === 'approaching').length;
    return ((onTime / services.length) * 100).toFixed(1);
}

function pctColor(pct) {
    if (pct >= 80) return '#10b981';
    if (pct >= 50) return '#f59e0b';
    return '#ef4444';
}

function assignBusArea(lat, lon) {
    let nearest = BUS_AREAS[0];
    let bestDist = Infinity;
    for (const area of BUS_AREAS) {
        const d = (lat - area.lat) ** 2 + (lon - area.lon) ** 2;
        if (d < bestDist) { bestDist = d; nearest = area; }
    }
    return nearest.id;
}

const RAIL_STATIONS = {
    LAN: { name: 'Lancaster', lat: 54.0478, lon: -2.8055 },
    PRE: { name: 'Preston', lat: 53.7570, lon: -2.7084 },
    BPN: { name: 'Blackpool North', lat: 53.8214, lon: -3.0493 },
    MOS: { name: 'Morecambe', lat: 54.0714, lon: -2.8633 },
    CNF: { name: 'Carnforth', lat: 54.1302, lon: -2.7703 },
};

// Operator brand colours
const OPERATOR_COLORS = {
    NT: { color: '#0d4da1', name: 'Northern' },           // Northern blue
    TP: { color: '#d81e5b', name: 'TransPennine Express' }, // TPE magenta
    VT: { color: '#e42313', name: 'Avanti West Coast' },   // Avanti red
    _default: { color: '#6366f1', name: 'Other' },
};

// Rail route corridors with waypoints following real track alignments
const RAIL_ROUTES = [
    {
        id: 'wcml-north',
        name: 'West Coast Main Line (North)',
        operators: ['VT', 'TP', 'NT'],
        waypoints: [
            [53.7570, -2.7084],  // Preston
            [53.7915, -2.7165],  // Broughton area
            [53.8360, -2.7270],  // Barton & Broughton
            [53.8827, -2.7768],  // Garstang & Catterall
            [53.9350, -2.7950],  // Bay Horse
            [53.9780, -2.8020],  // Galgate
            [54.0478, -2.8055],  // Lancaster
        ],
    },
    {
        id: 'wcml-carnforth',
        name: 'West Coast Main Line (Carnforth)',
        operators: ['VT', 'NT'],
        waypoints: [
            [54.0478, -2.8055],  // Lancaster
            [54.0650, -2.8020],  // Hest Bank area
            [54.0900, -2.7850],  // Bolton-le-Sands
            [54.1302, -2.7703],  // Carnforth
        ],
    },
    {
        id: 'morecambe-branch',
        name: 'Morecambe Branch',
        operators: ['NT'],
        waypoints: [
            [54.0478, -2.8055],  // Lancaster
            [54.0549, -2.8468],  // Lancaster (Greaves)
            [54.0714, -2.8633],  // Morecambe
        ],
    },
    {
        id: 'blackpool-line',
        name: 'Blackpool Line',
        operators: ['NT'],
        waypoints: [
            [53.7570, -2.7084],  // Preston
            [53.7700, -2.7500],  // Lea Road area
            [53.7880, -2.8200],  // Kirkham area
            [53.8060, -2.8750],  // Poulton curve
            [53.8184, -2.9200],  // Layton area
            [53.8214, -3.0493],  // Blackpool North
        ],
    },
    {
        id: 'poulton-line',
        name: 'Poulton to Preston via Fylde',
        operators: ['NT'],
        waypoints: [
            [53.7570, -2.7084],  // Preston
            [53.7700, -2.7500],  // Lea Road area
            [53.7880, -2.8200],  // Kirkham
            [53.8480, -2.8600],  // Singleton area
            [53.9225, -3.0122],  // Poulton-le-Fylde
        ],
    },
];

/** Stable ID for a service — used to identify which ones the user is tracking on the map. */
function serviceKey(svc) {
    return svc.train_id || [svc.station_crs, svc.scheduled_time, svc.destination].filter(Boolean).join('-');
}

// Stable marker identity — one per bus vehicle or one per rail service. Used
// to diff marker sets between updates so we can reuse existing DOM instead of
// tearing down and rebuilding hundreds of divIcons every SSE frame.
function markerKey(svc, viewType) {
    if (viewType === 'bus') {
        return `bus:${svc.operator_noc || ''}:${svc.vehicle_ref || svc.recorded_at || ''}`;
    }
    return `rail:${serviceKey(svc)}`;
}

export default function LiveMapView({ mapRef, leafletRef }) {
    const [viewType, setViewType] = useState('bus');
    const [autoRefresh, setAutoRefresh] = useState(true);
    const [liveData, setLiveData] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [selectedService, setSelectedService] = useState(null);
    const [expandedAreas, setExpandedAreas] = useState({});
    const [trackedServices, setTrackedServices] = useState(new Set());
    // Ref mirror so plotMarkers can read the current tracked set without being
    // re-created on every toggle (which would cascade into an unnecessary refetch).
    const trackedServicesRef = useRef(trackedServices);
    useEffect(() => { trackedServicesRef.current = trackedServices; }, [trackedServices]);
    const markersLayerRef = useRef(null);
    // key -> { marker, sig } — lets plotMarkers diff incrementally instead of
    // rebuilding every divIcon on each SSE frame. With ~270 live buses that
    // teardown dominated frame time; setLatLng on existing markers is ~free.
    const markersByKeyRef = useRef(new Map());
    // Deduped L.divIcon pool keyed by a signature string (color+size+bearing+live).
    // Two buses with the same colour/bearing share an icon factory.
    const iconCacheRef = useRef(new Map());
    // Latest svc per key so the click handler (bound once) always reads fresh data.
    const markerDataRef = useRef(new Map());
    const routesLayerRef = useRef(null);
    const fittedViewRef = useRef(null);
    // Tracks the AbortController for the in-flight fetchLiveData call so a
    // subsequent invocation (or unmount) can cancel stale responses before
    // they clobber newer state.
    const fetchAbortRef = useRef(null);

    const getStatusColor = (status) => {
        switch (status) {
            case 'on-time':
            case 'approaching': return '#10b981';
            case 'delayed': return '#f59e0b';
            case 'cancelled': return '#ef4444';
            default: return '#3b82f6';
        }
    };

    // Draw rail route corridors on the map (Apple Maps style)
    const plotRoutes = useCallback(() => {
        const L = leafletRef?.current;
        const map = mapRef?.current;
        if (!L || !map) return;

        if (routesLayerRef.current) {
            map.removeLayer(routesLayerRef.current);
            routesLayerRef.current = null;
        }

        if (viewType !== 'rail') return;

        const RAIL_BLUE = '#4ea3ff';
        const layers = [];

        for (const route of RAIL_ROUTES) {
            // Outer glow halo
            layers.push(L.polyline(route.waypoints, {
                color: RAIL_BLUE,
                weight: 7,
                opacity: 0.18,
                smoothFactor: 1.5,
                lineCap: 'round',
                lineJoin: 'round',
                interactive: false,
            }));
            // Inner bright line
            const inner = L.polyline(route.waypoints, {
                color: RAIL_BLUE,
                weight: 2.5,
                opacity: 0.95,
                smoothFactor: 1.5,
                lineCap: 'round',
                lineJoin: 'round',
            });
            inner.bindTooltip(route.name, { sticky: true, opacity: 0.85 });
            layers.push(inner);

            // "National Rail" label at the midpoint of the route
            const mid = route.waypoints[Math.floor(route.waypoints.length / 2)];
            const label = L.marker(mid, {
                interactive: false,
                icon: L.divIcon({
                    className: 'rail-route-label',
                    html: '<span>National Rail</span>',
                    iconSize: [80, 14],
                    iconAnchor: [40, 7],
                }),
            });
            layers.push(label);
        }

        // Station dots at every endpoint
        for (const station of Object.values(RAIL_STATIONS)) {
            layers.push(L.circleMarker([station.lat, station.lon], {
                radius: 3.5,
                color: '#ffffff',
                weight: 1.5,
                fillColor: RAIL_BLUE,
                fillOpacity: 1,
                interactive: false,
            }));
        }

        routesLayerRef.current = L.layerGroup(layers).addTo(map);
    }, [viewType, mapRef, leafletRef]);

    useEffect(() => { plotRoutes(); }, [plotRoutes]);

    // Build (or reuse) an L.divIcon for the given signature. Sharing icon
    // factories across identical markers is cheaper than constructing a fresh
    // divIcon per vehicle on each frame.
    const getIcon = useCallback((L, sig, color, size, isLive, hasBearing, bearing) => {
        const cache = iconCacheRef.current;
        const hit = cache.get(sig);
        if (hit) return hit;
        const icon = hasBearing
            ? L.divIcon({
                className: 'live-marker live-marker-bearing',
                html: `<div style="width:${size}px;height:${size}px;transform:rotate(${bearing}deg);display:flex;align-items:center;justify-content:center"><div style="width:0;height:0;border-left:${size / 2}px solid transparent;border-right:${size / 2}px solid transparent;border-bottom:${size}px solid ${color};filter:drop-shadow(0 1px 2px rgba(0,0,0,0.3))"></div></div>`,
                iconSize: [size, size],
                iconAnchor: [size / 2, size / 2],
            })
            : L.divIcon({
                className: 'live-marker',
                html: `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${color};border:2px solid ${isLive ? '#fbbf24' : '#fff'};box-shadow:0 1px 4px rgba(0,0,0,0.3);${isLive ? 'animation:live-pulse 2s infinite;' : ''}"></div>`,
                iconSize: [size, size],
                iconAnchor: [size / 2, size / 2],
            });
        cache.set(sig, icon);
        return icon;
    }, []);

    const popupHtml = useCallback((svc, color) => {
        const label = viewType === 'bus'
            ? `Bus ${esc(svc.route || svc.published_line_name || '')} \u2192 ${esc(svc.destination || svc.destination_name || 'Unknown')}`
            : `${esc(svc.station_name || '')} \u2192 ${esc(svc.destination || 'Unknown')} (${esc(svc.operator || '')})`;
        const statusText = svc.status ? esc(svc.status.replace('-', ' ')) : '';
        const delayText = svc.delay_mins ? ` (${svc.delay_mins > 0 ? '+' : ''}${esc(svc.delay_mins)} min)` : '';
        return `<div style="font-size:0.85rem;min-width:140px"><strong>${label}</strong><br/><span style="color:${color};font-weight:600">${statusText}${delayText}</span><br/><span style="color:#64748b">${esc(svc.expected || svc.expected_time || svc.scheduled || '')}</span></div>`;
    }, [viewType]);

    // Diff the incoming service set against existing markers. Unchanged
    // markers stay put; moved ones get setLatLng (no DOM churn); restyled
    // ones get setIcon; vanished ones are removed; new ones are added.
    const plotMarkers = useCallback((services) => {
        const L = leafletRef?.current;
        const map = mapRef?.current;
        if (!L || !map) return;

        if (!markersLayerRef.current) {
            markersLayerRef.current = L.layerGroup().addTo(map);
        }
        const layer = markersLayerRef.current;
        const byKey = markersByKeyRef.current;
        const dataByKey = markerDataRef.current;
        const seen = new Set();
        const firstPlot = byKey.size === 0;

        for (const svc of services) {
            if (viewType === 'rail' && !trackedServicesRef.current.has(serviceKey(svc))) continue;
            const pos = svc.gps_position;
            if (!pos || pos.lat == null || pos.lon == null) continue;

            const opCode = svc.operator_code || '';
            const opColor = (OPERATOR_COLORS[opCode] || OPERATOR_COLORS._default).color;
            const color = (viewType === 'rail' && (svc.status === 'on-time' || !svc.status))
                ? opColor : getStatusColor(svc.status);
            const isLive = svc.marker_type === 'live';
            const size = isLive ? 18 : 14;
            const bearingRaw = viewType === 'bus' ? svc.bearing : null;
            const hasBearing = typeof bearingRaw === 'number' && !Number.isNaN(bearingRaw);
            const bearing = hasBearing ? Math.round(((bearingRaw % 360) + 360) % 360) : 0;
            const sig = `${hasBearing ? 'b' : 'd'}|${color}|${size}|${isLive ? 1 : 0}|${bearing}`;

            const key = markerKey(svc, viewType);
            seen.add(key);
            dataByKey.set(key, svc);

            const existing = byKey.get(key);
            if (existing) {
                existing.marker.setLatLng([pos.lat, pos.lon]);
                if (existing.sig !== sig) {
                    existing.marker.setIcon(getIcon(L, sig, color, size, isLive, hasBearing, bearing));
                    existing.sig = sig;
                }
                existing.marker.setPopupContent(popupHtml(svc, color));
            } else {
                const icon = getIcon(L, sig, color, size, isLive, hasBearing, bearing);
                const marker = L.marker([pos.lat, pos.lon], { icon }).bindPopup(popupHtml(svc, color));
                marker.on('click', () => {
                    const latest = markerDataRef.current.get(key);
                    if (latest) setSelectedService(latest);
                });
                layer.addLayer(marker);
                byKey.set(key, { marker, sig });
            }
        }

        for (const [key, entry] of byKey) {
            if (!seen.has(key)) {
                layer.removeLayer(entry.marker);
                byKey.delete(key);
                dataByKey.delete(key);
            }
        }

        // Fit map the first time we plot markers for this viewType. Uses the
        // just-populated byKey rather than a throwaway array so we don't
        // walk the service list twice.
        if (firstPlot && byKey.size > 0 && fittedViewRef.current !== viewType) {
            fittedViewRef.current = viewType;
            const latLngs = [];
            for (const { marker } of byKey.values()) latLngs.push(marker.getLatLng());
            const bounds = L.latLngBounds(latLngs);
            const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            if (reducedMotion) {
                map.fitBounds(bounds, { padding: [40, 40], maxZoom: 11 });
            } else {
                map.flyToBounds(bounds, { padding: [40, 40], maxZoom: 11, duration: 1 });
            }
        }
    }, [viewType, mapRef, leafletRef, getIcon, popupHtml]);

    // Turn a /api/feeds/bus-shaped JSON payload into the services array
    // shape used by the rest of the component. Shared between the initial
    // fetch and the SSE event handler so they can't drift.
    const busPayloadToServices = useCallback((json) => {
        const services = [];
        const positions = json?.positions || {};
        for (const [noc, posArr] of Object.entries(positions)) {
            for (const pos of posArr) {
                const delay = pos.delay_seconds || 0;
                services.push({
                    ...pos,
                    operator_noc: noc,
                    status: delay > 120 ? 'delayed' : 'on-time',
                    delay_mins: Math.round(delay / 60),
                    gps_position: pos.longitude != null && pos.latitude != null
                        ? { lat: pos.latitude, lon: pos.longitude }
                        : pos.gps_position || null,
                });
            }
        }
        return services;
    }, []);

    const fetchLiveData = useCallback(async () => {
        // Cancel any previous in-flight request so its (possibly slower)
        // response can't overwrite the data we're about to fetch.
        if (fetchAbortRef.current) {
            fetchAbortRef.current.abort();
        }
        const controller = new AbortController();
        fetchAbortRef.current = controller;
        const { signal } = controller;

        setIsLoading(true);
        try {
            let data;
            if (viewType === 'bus') {
                const res = await fetch('/api/feeds/bus', { signal });
                if (!res.ok) throw new Error();
                const json = await res.json();
                data = { departures: busPayloadToServices(json) };
            } else {
                const services = [];

                // Fetch departure boards for each station
                const depFetches = Object.entries(RAIL_STATIONS).map(async ([crs, station]) => {
                    try {
                        const res = await fetch(`/api/rail/departures/${crs}`, { signal });
                        if (!res.ok) return;
                        const json = await res.json();
                        for (const dep of (json.departures || [])) {
                            services.push({
                                ...dep,
                                station_crs: crs,
                                station_name: station.name,
                                gps_position: { lat: station.lat, lon: station.lon },
                                delay_mins: dep.delay_mins || 0,
                                marker_type: 'departure',
                            });
                        }
                    } catch (err) {
                        // Re-throw aborts so Promise.all below rejects and the
                        // outer catch can ignore the stale response cleanly.
                        if (err.name === 'AbortError') throw err;
                        /* individual station failure */
                    }
                });

                // Fetch live TRUST train positions (en-route trains)
                const posFetch = fetch('/api/feeds/trains/positions', { signal })
                    .then(res => res.ok ? res.json() : { trains: [] })
                    .then(json => {
                        for (const t of (json.trains || [])) {
                            services.push({
                                destination: t.station_name,
                                operator: `TOC ${t.toc_id}`,
                                status: t.variation_status === 'LATE' ? 'delayed'
                                    : t.status === 'cancelled' ? 'cancelled' : 'on-time',
                                delay_mins: t.variation_mins || 0,
                                platform: t.platform,
                                scheduled_time: '',
                                expected_time: '',
                                station_crs: t.station_crs,
                                station_name: t.station_name,
                                train_id: t.train_id,
                                gps_position: { lat: t.latitude, lon: t.longitude },
                                marker_type: 'live',
                            });
                        }
                    })
                    .catch(err => {
                        if (err && err.name === 'AbortError') throw err;
                    });

                await Promise.all([...depFetches, posFetch]);
                data = { departures: services };
            }
            if (signal.aborted) return;
            setLiveData(data);
            plotMarkers(data.departures || []);
        } catch (err) {
            if (err && err.name === 'AbortError') return;
            if (signal.aborted) return;
            setLiveData({ departures: [] });
        } finally {
            // Only clear loading state if this call is still the active one.
            // A newer call will have replaced fetchAbortRef.current already.
            if (fetchAbortRef.current === controller) {
                fetchAbortRef.current = null;
                setIsLoading(false);
            }
        }
    }, [viewType, plotMarkers, busPayloadToServices]);

    // When switching view types, clear any tracked services from the previous view.
    // Also drop every marker from the map so the new view starts fresh and the
    // "fit bounds once per viewType" heuristic can fire again.
    useEffect(() => {
        setTrackedServices(new Set());
        const layer = markersLayerRef.current;
        if (layer) {
            layer.clearLayers();
        }
        markersByKeyRef.current.clear();
        markerDataRef.current.clear();
    }, [viewType]);

    useEffect(() => { fetchLiveData(); }, [fetchLiveData]);

    // Subscribe to the bus SSE stream while the bus view is active. Falls
    // back silently to the polling interval below if the browser lacks
    // EventSource or the server is unreachable.
    useEffect(() => {
        if (viewType !== 'bus' || typeof EventSource === 'undefined') return;
        let source;
        try {
            source = new EventSource('/api/feeds/stream/bus');
        } catch {
            return;
        }
        source.onmessage = (evt) => {
            try {
                const json = JSON.parse(evt.data);
                const services = busPayloadToServices(json);
                setLiveData({ departures: services });
                plotMarkers(services);
            } catch {
                // Malformed frame — ignore and wait for the next one.
            }
        };
        source.onerror = () => { /* EventSource will auto-reconnect */ };
        return () => source.close();
    }, [viewType, busPayloadToServices, plotMarkers]);

    useEffect(() => {
        if (!autoRefresh) return;
        const interval = setInterval(fetchLiveData, 20000);
        return () => clearInterval(interval);
    }, [autoRefresh, fetchLiveData]);

    // Re-plot whenever the tracked set changes. Only matters for rail view —
    // in bus view every vehicle is plotted regardless of tracking, so skip
    // the churn entirely.
    useEffect(() => {
        if (viewType !== 'rail') return;
        if (liveData) plotMarkers(liveData.departures || []);
    }, [trackedServices]);

    // Cleanup markers and routes on unmount
    useEffect(() => {
        return () => {
            const map = mapRef?.current;
            if (map && markersLayerRef.current) map.removeLayer(markersLayerRef.current);
            if (map && routesLayerRef.current) map.removeLayer(routesLayerRef.current);
        };
    }, [mapRef]);

    // Abort any in-flight fetchLiveData when the component unmounts so a
    // late response can't call setState on an unmounted component.
    useEffect(() => {
        return () => {
            if (fetchAbortRef.current) {
                fetchAbortRef.current.abort();
                fetchAbortRef.current = null;
            }
        };
    }, []);

    const services = liveData?.departures || [];

    // Group bus services by geographic area. Memoised so unrelated re-renders
    // (selectedService, modal toggles, auto-refresh countdown) don't re-walk
    // 200+ services on every paint.
    const busGroups = useMemo(() => {
        if (viewType !== 'bus') return null;
        const groups = {};
        for (const svc of services) {
            const pos = svc.gps_position;
            const areaId = pos ? assignBusArea(pos.lat, pos.lon) : 'unknown';
            if (!groups[areaId]) groups[areaId] = [];
            groups[areaId].push(svc);
        }
        return BUS_AREAS
            .filter(a => groups[a.id]?.length)
            .map(a => ({ ...a, services: groups[a.id] }));
    }, [viewType, services]);

    // Group rail services by station
    const railGroups = useMemo(() => {
        if (viewType !== 'rail') return null;
        const groups = {};
        for (const svc of services) {
            const crs = svc.station_crs || 'other';
            if (!groups[crs]) groups[crs] = [];
            groups[crs].push(svc);
        }
        return Object.entries(RAIL_STATIONS)
            .filter(([crs]) => groups[crs]?.length)
            .map(([crs, station]) => ({
                id: crs,
                name: station.name,
                lat: station.lat,
                lon: station.lon,
                services: groups[crs],
            }));
    }, [viewType, services]);

    return (
        <div className="map-overlay">

            <div className="search-box">
                <div className="section-title">{'\uD83D\uDDFA\uFE0F'} Live Map</div>

                {/* View Type Toggle */}
                <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <button
                        onClick={() => setViewType('bus')}
                        className={`filter-chip ${viewType === 'bus' ? 'active' : ''}`}
                        style={viewType === 'bus' ? { backgroundColor: '#10b981', borderColor: '#10b981', color: '#fff' } : {}}
                    >
                        {'\uD83D\uDE8C'} Bus
                    </button>
                    <button
                        onClick={() => setViewType('rail')}
                        className={`filter-chip ${viewType === 'rail' ? 'active' : ''}`}
                        style={viewType === 'rail' ? { backgroundColor: '#8b5cf6', borderColor: '#8b5cf6', color: '#fff' } : {}}
                    >
                        {'\uD83D\uDE86'} Train
                    </button>
                </div>

                {/* Auto-refresh toggle */}
                <button
                    onClick={() => setAutoRefresh(!autoRefresh)}
                    style={{
                        padding: '0.3rem 0.6rem',
                        marginBottom: '0.6rem',
                        borderRadius: '0.375rem',
                        border: 'none',
                        backgroundColor: autoRefresh ? '#3b82f6' : '#e2e8f0',
                        color: autoRefresh ? '#fff' : '#1e293b',
                        cursor: 'pointer',
                        fontWeight: 500,
                        fontSize: '0.7rem',
                        alignSelf: 'flex-start',
                    }}
                >
                    {autoRefresh ? '\u2713 Auto-refresh 20s' : '\u2717 Auto-refresh off'}
                </button>

                {/* Stats line */}
                <div style={{ fontSize: '0.8rem', color: '#64748b', marginBottom: '0.75rem' }}>
                    {isLoading ? 'Loading...' : (
                        <>
                            {services.length} service{services.length !== 1 ? 's' : ''} found
                            {viewType === 'rail' && trackedServices.size > 0 && ` \u00B7 ${trackedServices.size} tracked`}
                        </>
                    )}
                </div>

                {/* Services list */}
                <div style={{ maxHeight: '280px', overflowY: 'auto' }}>
                    {services.length === 0 && !isLoading ? (
                        <div style={{ textAlign: 'center', padding: '1.5rem 0', color: '#94a3b8' }}>
                            <p style={{ marginBottom: '0.25rem' }}>No live {viewType === 'bus' ? 'bus' : 'train'} data available</p>
                            <p style={{ fontSize: '0.8rem' }}>Live feeds require connection to the Lancaster University network</p>
                        </div>
                    ) : viewType === 'bus' && busGroups ? (
                        busGroups.map(group => {
                            const isOpen = !!expandedAreas[group.id];
                            return (
                            <div key={group.id} style={{ marginBottom: '0.4rem' }}>
                                <div
                                    onClick={() => {
                                        setExpandedAreas(prev => ({ ...prev, [group.id]: !prev[group.id] }));
                                        const map = mapRef?.current;
                                        if (map && !isOpen) map.flyTo([group.lat, group.lon], 14, { duration: 0.8 });
                                    }}
                                    style={{
                                        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                                        padding: '0.4rem 0.5rem',
                                        backgroundColor: isOpen ? '#e0f2fe' : '#f1f5f9',
                                        borderRadius: '0.375rem',
                                        cursor: 'pointer',
                                        transition: 'background-color 0.15s',
                                    }}
                                >
                                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                                        <span style={{
                                            display: 'inline-block', fontSize: '0.65rem',
                                            transition: 'transform 0.2s',
                                            transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)',
                                        }}>&#9654;</span>
                                        <span style={{ fontWeight: 700, fontSize: '0.78rem', color: '#334155' }}>
                                            {group.name}
                                        </span>
                                    </span>
                                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.7rem', fontWeight: 500 }}>
                                        {(() => { const p = onTimePct(group.services); return p !== null && (
                                            <span style={{ color: pctColor(parseFloat(p)) }}>{p}%</span>
                                        ); })()}
                                        <span style={{ color: '#64748b' }}>
                                            {group.services.length} bus{group.services.length !== 1 ? 'es' : ''}
                                        </span>
                                    </span>
                                </div>
                                {isOpen && (
                                    <div style={{ marginTop: '0.25rem' }}>
                                        {group.services.slice(0, 8).map((svc, idx) => (
                                            <div
                                                key={idx}
                                                onClick={() => {
                                                    setSelectedService(svc);
                                                    const map = mapRef?.current;
                                                    const pos = svc.gps_position;
                                                    if (map && pos) map.flyTo([pos.lat, pos.lon], 16, { duration: 0.8 });
                                                }}
                                                style={{
                                                    padding: '0.4rem 0.5rem 0.4rem 0.75rem',
                                                    marginBottom: '0.25rem',
                                                    backgroundColor: selectedService === svc ? '#eff6ff' : '#f8fafc',
                                                    borderLeft: `3px solid ${getStatusColor(svc.status)}`,
                                                    borderRadius: '0.25rem',
                                                    cursor: 'pointer',
                                                    fontSize: '0.8rem',
                                                    transition: 'background-color 0.15s',
                                                }}
                                            >
                                                <div style={{ fontWeight: 600, color: '#1e293b' }}>
                                                    {svc.published_line_name || svc.route || '?'} → {svc.destination_name || svc.destination || 'Unknown'}
                                                </div>
                                                <div style={{ color: '#64748b', marginTop: '0.1rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem' }}>
                                                    <span style={{ color: getStatusColor(svc.status), fontWeight: 500 }}>
                                                        {(svc.status || '').replace('-', ' ')}
                                                        {svc.delay_mins ? ` (+${svc.delay_mins}m)` : ''}
                                                    </span>
                                                    <span style={{ color: '#94a3b8' }}>{svc.operator_name || svc.operator_noc || ''}</span>
                                                </div>
                                            </div>
                                        ))}
                                        {group.services.length > 8 && (
                                            <p style={{ color: '#94a3b8', fontSize: '0.7rem', textAlign: 'center', margin: '0.15rem 0 0' }}>
                                                +{group.services.length - 8} more
                                            </p>
                                        )}
                                    </div>
                                )}
                            </div>
                            );
                        })
                    ) : railGroups ? (
                        railGroups.map(group => {
                            const isOpen = !!expandedAreas[group.id];
                            const liveCount = group.services.filter(s => s.marker_type === 'live').length;
                            return (
                            <div key={group.id} style={{ marginBottom: '0.4rem' }}>
                                <div
                                    onClick={() => {
                                        setExpandedAreas(prev => ({ ...prev, [group.id]: !prev[group.id] }));
                                        const map = mapRef?.current;
                                        if (map && !isOpen) map.flyTo([group.lat, group.lon], 14, { duration: 0.8 });
                                    }}
                                    style={{
                                        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                                        padding: '0.4rem 0.5rem',
                                        backgroundColor: isOpen ? '#ede9fe' : '#f1f5f9',
                                        borderRadius: '0.375rem',
                                        cursor: 'pointer',
                                        transition: 'background-color 0.15s',
                                    }}
                                >
                                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                                        <span style={{
                                            display: 'inline-block', fontSize: '0.65rem',
                                            transition: 'transform 0.2s',
                                            transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)',
                                        }}>&#9654;</span>
                                        <span style={{ fontWeight: 700, fontSize: '0.78rem', color: '#334155' }}>
                                            {group.name}
                                        </span>
                                    </span>
                                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.7rem', fontWeight: 500 }}>
                                        {(() => { const p = onTimePct(group.services); return p !== null && (
                                            <span style={{ color: pctColor(parseFloat(p)) }}>{p}%</span>
                                        ); })()}
                                        <span style={{ color: '#64748b' }}>
                                            {group.services.length} train{group.services.length !== 1 ? 's' : ''}
                                            {liveCount > 0 && ` · ${liveCount} live`}
                                        </span>
                                    </span>
                                </div>
                                {isOpen && (
                                    <div style={{ marginTop: '0.25rem' }}>
                                        {group.services.slice(0, 8).map((svc, idx) => {
                                            const key = serviceKey(svc);
                                            const isTracked = trackedServices.has(key);
                                            return (
                                            <div
                                                key={idx}
                                                onClick={() => {
                                                    setSelectedService(svc);
                                                    const map = mapRef?.current;
                                                    const pos = svc.gps_position;
                                                    if (map && pos) map.flyTo([pos.lat, pos.lon], 16, { duration: 0.8 });
                                                }}
                                                style={{
                                                    padding: '0.4rem 0.5rem 0.4rem 0.75rem',
                                                    marginBottom: '0.25rem',
                                                    backgroundColor: selectedService === svc ? '#eff6ff' : '#f8fafc',
                                                    borderLeft: `3px solid ${getStatusColor(svc.status)}`,
                                                    borderRadius: '0.25rem',
                                                    cursor: 'pointer',
                                                    fontSize: '0.8rem',
                                                    transition: 'background-color 0.15s',
                                                }}
                                            >
                                                <div style={{ fontWeight: 600, color: '#1e293b', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.25rem' }}>
                                                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                                        {svc.marker_type === 'live' && (
                                                            <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#fbbf24', display: 'inline-block', flexShrink: 0 }} />
                                                        )}
                                                        {svc.marker_type === 'live'
                                                            ? `At ${svc.station_name || 'Unknown'}`
                                                            : `→ ${svc.destination || 'Unknown'}`
                                                        }
                                                    </span>
                                                    <button
                                                        onClick={e => {
                                                            e.stopPropagation();
                                                            setTrackedServices(prev => {
                                                                const next = new Set(prev);
                                                                if (next.has(key)) next.delete(key); else next.add(key);
                                                                return next;
                                                            });
                                                        }}
                                                        style={{
                                                            flexShrink: 0, fontSize: '0.65rem', fontWeight: 700,
                                                            padding: '0.12rem 0.4rem', borderRadius: '0.25rem',
                                                            border: `1px solid ${isTracked ? '#6ee7b7' : '#e2e8f0'}`,
                                                            cursor: 'pointer',
                                                            backgroundColor: isTracked ? '#d1fae5' : '#f8fafc',
                                                            color: isTracked ? '#065f46' : '#94a3b8',
                                                            transition: 'all 0.15s',
                                                        }}
                                                    >
                                                        {isTracked ? '● Track' : '○ Track'}
                                                    </button>
                                                </div>
                                                <div style={{ color: '#64748b', marginTop: '0.1rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem' }}>
                                                    <span style={{ color: getStatusColor(svc.status), fontWeight: 500 }}>
                                                        {(svc.status || '').replace('-', ' ')}
                                                        {svc.delay_mins ? ` (+${svc.delay_mins}m)` : ''}
                                                    </span>
                                                    <span style={{ color: '#94a3b8' }}>
                                                        {svc.platform ? `P${svc.platform}` : ''}
                                                        {svc.platform && (svc.expected_time || svc.scheduled_time) ? ' · ' : ''}
                                                        {svc.expected_time || svc.scheduled_time || ''}
                                                    </span>
                                                </div>
                                            </div>
                                            );
                                        })}
                                        {group.services.length > 8 && (
                                            <p style={{ color: '#94a3b8', fontSize: '0.7rem', textAlign: 'center', margin: '0.15rem 0 0' }}>
                                                +{group.services.length - 8} more
                                            </p>
                                        )}
                                    </div>
                                )}
                            </div>
                            );
                        })
                    ) : null}
                </div>
            </div>
        </div>
    );
}
