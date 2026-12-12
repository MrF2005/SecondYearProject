import { useState, useEffect, useCallback } from 'react';
import { getCached, setCached, TTL } from '../utils/sessionCache';

const ALERT_STATIONS = ['LAN', 'PRE', 'BPN', 'MOS', 'CNF'];
const STATION_NAMES = { LAN: 'Lancaster', PRE: 'Preston', BPN: 'Blackpool North', MOS: 'Morecambe', CNF: 'Carnforth' };

const SEVERITY_ORDER = { high: 0, medium: 1, low: 2 };

async function fetchRoadAlerts() {
    const out = [];
    try {
        const res = await fetch('/api/feeds/road');
        if (!res.ok) return out;
        const data = await res.json();
        (data.messages || []).forEach((msg, idx) => {
            out.push({
                id: `road-${idx}`,
                type: 'road',
                severity: 'medium',
                title: msg.location || 'Road Alert',
                description: msg.message || msg.text || JSON.stringify(msg),
                source: 'Highways England VMS',
                timestamp: msg.timestamp || null,
            });
        });
    } catch { /* road feed unavailable */ }
    return out;
}

async function fetchRailAlerts() {
    const out = [];
    await Promise.all(ALERT_STATIONS.map(async (crs) => {
        try {
            const res = await fetch(`/api/rail/departures/${crs}`);
            if (!res.ok) return;
            const data = await res.json();
            (data.departures || []).forEach((dep) => {
                const status = (dep.status || '').toLowerCase();
                if (status === 'cancelled') {
                    out.push({
                        id: `rail-cancel-${crs}-${dep.scheduled_time}-${dep.destination}`,
                        type: 'rail',
                        severity: 'high',
                        title: `Cancelled: ${STATION_NAMES[crs] || crs} to ${dep.destination}`,
                        description: `The ${dep.scheduled_time} ${dep.operator || ''} service to ${dep.destination} has been cancelled.`,
                        source: STATION_NAMES[crs] || crs,
                        timestamp: null,
                    });
                } else if (status === 'delayed' || (dep.delay_mins && dep.delay_mins >= 5)) {
                    const delayMins = dep.delay_mins || '?';
                    out.push({
                        id: `rail-delay-${crs}-${dep.scheduled_time}-${dep.destination}`,
                        type: 'rail',
                        severity: delayMins >= 15 ? 'high' : 'medium',
                        title: `Delayed: ${STATION_NAMES[crs] || crs} to ${dep.destination}`,
                        description: `The ${dep.scheduled_time} service to ${dep.destination} is delayed by ${delayMins} minute${delayMins !== 1 ? 's' : ''}. Expected: ${dep.expected_time || 'TBC'}.`,
                        source: STATION_NAMES[crs] || crs,
                        timestamp: null,
                    });
                }
            });
        } catch { /* individual station failure */ }
    }));
    return out;
}

async function fetchFeedStatusAlerts() {
    const out = [];
    try {
        const res = await fetch('/api/feeds/status');
        if (!res.ok) return out;
        const data = await res.json();
        const feeds = data.feeds || {};
        for (const [name, info] of Object.entries(feeds)) {
            if (info.error || info.connected === false) {
                out.push({
                    id: `feed-${name}`,
                    type: 'system',
                    severity: 'low',
                    title: `${name.charAt(0).toUpperCase() + name.slice(1)} feed unavailable`,
                    description: info.error || `The ${name} data feed is currently disconnected.`,
                    source: 'System',
                    timestamp: null,
                });
            }
        }
    } catch { /* status endpoint unavailable */ }
    return out;
}

export function useAlerts({ autoRefresh = true, intervalMs = 30000 } = {}) {
    const [alerts, setAlerts] = useState([]);
    const [isLoading, setIsLoading] = useState(true);
    const [lastUpdated, setLastUpdated] = useState(null);

    const fetchAlerts = useCallback(async () => {
        const cacheKey = 'alerts:all';
        const cached = getCached(cacheKey);
        if (cached) {
            setAlerts(cached);
            setLastUpdated(new Date());
            setIsLoading(false);
            return;
        }

        setIsLoading(true);
        const [road, rail, system] = await Promise.all([
            fetchRoadAlerts(),
            fetchRailAlerts(),
            fetchFeedStatusAlerts(),
        ]);
        const collected = [...road, ...rail, ...system];
        collected.sort((a, b) =>
            (SEVERITY_ORDER[a.severity] ?? 2) - (SEVERITY_ORDER[b.severity] ?? 2)
        );

        setCached(cacheKey, collected, TTL.departures);
        setAlerts(collected);
        setLastUpdated(new Date());
        setIsLoading(false);
    }, []);

    useEffect(() => { fetchAlerts(); }, [fetchAlerts]);

    useEffect(() => {
        if (!autoRefresh) return;
        const interval = setInterval(fetchAlerts, intervalMs);
        return () => clearInterval(interval);
    }, [autoRefresh, intervalMs, fetchAlerts]);

    return { alerts, isLoading, lastUpdated, refresh: fetchAlerts };
}
