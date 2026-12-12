// AI-assisted: Claude Sonnet 4.6, 2026-04-20
import {
    fetchRoutes,
    fetchWeather,
    loginUser,
} from './routesApi';

beforeEach(() => {
    sessionStorage.clear();
    vi.restoreAllMocks();
});

describe('fetchRoutes', () => {
    it('calls /api/routes with the expected query string', async () => {
        const payload = [{ start: 'Lancaster', destination: 'Preston' }];
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => payload,
        });
        vi.stubGlobal('fetch', fetchMock);

        const result = await fetchRoutes('Lancaster', 'Preston', ['bus'], '2026-04-20', '08:00');

        expect(result).toEqual(payload);
        expect(fetchMock).toHaveBeenCalledTimes(1);
        const url = fetchMock.mock.calls[0][0];
        expect(url).toContain('start=Lancaster');
        expect(url).toContain('destination=Preston');
        expect(url).toContain('filters=bus');
        expect(url).toContain('date=2026-04-20');
        expect(url).toContain('time=08%3A00');
    });

    it('strips the "accessibility" filter before hitting the backend', async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => [],
        });
        vi.stubGlobal('fetch', fetchMock);

        await fetchRoutes('A', 'B', ['bus', 'accessibility', 'train']);

        const url = fetchMock.mock.calls[0][0];
        // The server has no notion of an "accessibility" filter — that's a
        // frontend-only toggle, so the URL must omit it to avoid 400s.
        expect(url).toContain('filters=bus%2Ctrain');
        expect(url).not.toContain('accessibility');
    });

    it('serves subsequent identical queries from the session cache', async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => [{ cached: true }],
        });
        vi.stubGlobal('fetch', fetchMock);

        await fetchRoutes('A', 'B', ['bus']);
        await fetchRoutes('A', 'B', ['bus']);

        expect(fetchMock).toHaveBeenCalledTimes(1);
    });

    it('throws a descriptive error when the response is not ok', async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: false,
            status: 500,
            json: async () => ({}),
        });
        vi.stubGlobal('fetch', fetchMock);

        await expect(fetchRoutes('A', 'B', ['bus'])).rejects.toThrow('Failed to fetch routes');
    });
});

describe('fetchWeather', () => {
    it('caches on a 2-decimal key so nearby coords reuse the lookup', async () => {
        const payload = {
            temp: 10,
            feels_like: 8,
            condition: 'Cloudy',
            description: '',
            humidity: 70,
            wind_speed: 3,
            icon: '04d',
            location: 'Lancaster',
        };
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => payload,
        });
        vi.stubGlobal('fetch', fetchMock);

        await fetchWeather(54.04781, -2.80123);
        // Same lat/lon to 2dp — should NOT trigger a second network call.
        // Both round to "54.05" and "-2.80" via Number.toFixed(2).
        await fetchWeather(54.04999, -2.80321);

        expect(fetchMock).toHaveBeenCalledTimes(1);
    });
});

describe('loginUser', () => {
    it('POSTs JSON with credentials and returns the parsed body', async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            json: async () => ({ ok: true, user: { email: 'a@b' } }),
        });
        vi.stubGlobal('fetch', fetchMock);

        const result = await loginUser('a@b', 'hunter2');

        expect(result).toEqual({ ok: true, user: { email: 'a@b' } });
        const [, init] = fetchMock.mock.calls[0];
        expect(init.method).toBe('POST');
        expect(init.credentials).toBe('include');
        expect(init.headers['Content-Type']).toBe('application/json');
        expect(JSON.parse(init.body)).toEqual({ email: 'a@b', password: 'hunter2' });
    });

    it('surfaces the server-reported error message on failure', async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: false,
            json: async () => ({ error: 'Invalid credentials' }),
        });
        vi.stubGlobal('fetch', fetchMock);

        await expect(loginUser('a@b', 'wrong')).rejects.toThrow('Invalid credentials');
    });
});
