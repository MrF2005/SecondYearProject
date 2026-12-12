// Thin sessionStorage cache — cleared automatically when the tab closes.
// TTLs keep live data fresh while avoiding redundant requests within a session.
export const TTL = {
    routes:     5 * 60 * 1000,   // 5 min  — journey results
    departures:      60 * 1000,  // 1 min  — live departures
    weather:    5 * 60 * 1000,   // 5 min  — weather condition
    tracker:        30 * 1000,   // 30 sec — bus/train proximity list
};

export function getCached(key) {
    try {
        const raw = sessionStorage.getItem(key);
        if (!raw) return null;
        const { data, expires } = JSON.parse(raw);
        if (Date.now() > expires) { sessionStorage.removeItem(key); return null; }
        return data;
    } catch { return null; }
}

export function setCached(key, data, ttlMs) {
    try {
        sessionStorage.setItem(key, JSON.stringify({ data, expires: Date.now() + ttlMs }));
    } catch { /* storage full / unavailable — silently ignore */ }
}

export function clearCached(key) {
    try { sessionStorage.removeItem(key); } catch { /* ignore */ }
}
