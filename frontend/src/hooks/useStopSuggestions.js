import { useEffect, useRef, useState } from 'react';
import { searchBusStops } from '../api/routesApi';

// Module-level shared cache: every component using the hook benefits.
const CACHE_TTL_MS = 60_000;
const cache = new Map();       // normalized query → { ts, names }
const inFlight = new Map();    // normalized query → Promise<names>

function normalize(q) {
    return (q || '').trim().toLowerCase();
}

async function fetchAndCache(normalized, limit) {
    const pending = inFlight.get(normalized);
    if (pending) return pending;
    const promise = (async () => {
        const stops = await searchBusStops(normalized);
        const names = Array.from(new Set(stops.map(s => s.common_name))).slice(0, limit);
        cache.set(normalized, { ts: Date.now(), names });
        return names;
    })().finally(() => inFlight.delete(normalized));
    inFlight.set(normalized, promise);
    return promise;
}

/**
 * Shared debounced stop-name suggestion hook. Caches results across all
 * callers for 60s and deduplicates concurrent requests for the same query.
 *
 *   const { suggestions, loading } = useStopSuggestions(query, {
 *     limit: 8, debounceMs: 300, fallback: LOCATIONS, enabled: true,
 *   });
 */
export function useStopSuggestions(query, options = {}) {
    const {
        limit = 8,
        debounceMs = 300,
        fallback = [],
        enabled = true,
        minLength = 2,
    } = options;

    // Callers frequently pass an inline array for `fallback`, which would
    // be a fresh reference on every render and force the effect to re-run
    // in a loop. Read it through a ref so the effect ignores identity churn.
    const fallbackRef = useRef(fallback);
    fallbackRef.current = fallback;

    const [suggestions, setSuggestions] = useState(fallback);
    const [loading, setLoading] = useState(false);
    // Bump on every invocation so stale responses can be discarded.
    const requestIdRef = useRef(0);

    useEffect(() => {
        if (!enabled) return;
        if (!query || query.length < minLength) {
            setSuggestions(fallbackRef.current);
            setLoading(false);
            return;
        }

        const normalized = normalize(query);

        const cached = cache.get(normalized);
        if (cached && (Date.now() - cached.ts) < CACHE_TTL_MS) {
            setSuggestions(cached.names.length > 0 ? cached.names : fallbackRef.current);
            setLoading(false);
            return;
        }

        setLoading(true);
        const myRequestId = ++requestIdRef.current;
        const timer = setTimeout(() => {
            fetchAndCache(normalized, limit)
                .then((names) => {
                    if (requestIdRef.current !== myRequestId) return; // stale
                    setSuggestions(names.length > 0 ? names : fallbackRef.current);
                })
                .catch(() => {
                    if (requestIdRef.current !== myRequestId) return;
                    setSuggestions(fallbackRef.current);
                })
                .finally(() => {
                    if (requestIdRef.current === myRequestId) setLoading(false);
                });
        }, debounceMs);

        return () => clearTimeout(timer);
    }, [query, enabled, limit, debounceMs, minLength]);

    return { suggestions, loading };
}
