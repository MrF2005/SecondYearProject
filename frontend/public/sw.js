// InterLinkNorth Service Worker
// Strategies:
//   - App shell (HTML, CSS, JS, assets): Cache-first, updated on each new deploy
//   - Map tiles (OpenStreetMap): Stale-while-revalidate, max 200 tiles (~2MB cap)
//   - API responses: Network-first with no caching (live data must be fresh)

const SHELL_CACHE  = 'interlinknorth-shell-v1';
const TILES_CACHE  = 'interlinknorth-tiles-v1';
const MAX_TILES    = 200;

const SHELL_URLS = [
    '/',
    '/manifest.json',
];

// ── Install: pre-cache the app shell ─────────────────────────────
self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(SHELL_CACHE)
            .then(cache => cache.addAll(SHELL_URLS))
            .then(() => self.skipWaiting())
    );
});

// ── Activate: remove stale caches ────────────────────────────────
self.addEventListener('activate', event => {
    event.waitUntil(
        caches.keys()
            .then(keys => Promise.all(
                keys
                    .filter(k => k !== SHELL_CACHE && k !== TILES_CACHE)
                    .map(k => caches.delete(k))
            ))
            .then(() => clients.claim())
    );
});

// ── Fetch: route by request type ─────────────────────────────────
self.addEventListener('fetch', event => {
    const { request } = event;
    const url = new URL(request.url);

    // 1. API calls — network only (never cache live data)
    if (url.pathname.startsWith('/api/')) {
        event.respondWith(fetch(request));
        return;
    }

    // 2. OpenStreetMap tiles — stale-while-revalidate with LRU cap
    if (url.hostname.endsWith('tile.openstreetmap.org')) {
        event.respondWith(tileStrategy(request));
        return;
    }

    // 3. App shell & static assets — cache-first, fallback to network
    event.respondWith(
        caches.match(request)
            .then(cached => cached || fetch(request).then(response => {
                // Cache successful GET responses for the shell
                if (request.method === 'GET' && response.ok) {
                    caches.open(SHELL_CACHE).then(cache => cache.put(request, response.clone()));
                }
                return response;
            }))
            .catch(() => caches.match('/'))  // Offline fallback: serve home shell
    );
});

// ── Tile strategy: stale-while-revalidate + LRU eviction ─────────
async function tileStrategy(request) {
    const cache = await caches.open(TILES_CACHE);
    const cached = await cache.match(request);

    // Revalidate in background regardless
    const networkFetch = fetch(request).then(async response => {
        if (response.ok) {
            await enforceTileCap(cache);
            await cache.put(request, response.clone());
        }
        return response;
    }).catch(() => null);

    // Return cached immediately if available, otherwise wait for network
    return cached || await networkFetch || new Response('', { status: 503 });
}

// ── Enforce 200-tile cap (simple FIFO eviction) ───────────────────
async function enforceTileCap(cache) {
    const keys = await cache.keys();
    if (keys.length >= MAX_TILES) {
        // Delete oldest entries to stay under the cap
        const toDelete = keys.slice(0, keys.length - MAX_TILES + 1);
        await Promise.all(toDelete.map(k => cache.delete(k)));
    }
}
