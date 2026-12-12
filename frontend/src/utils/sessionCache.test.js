import { getCached, setCached, clearCached, TTL } from './sessionCache';

beforeEach(() => sessionStorage.clear());

describe('TTL constants', () => {
    it('has sensible values', () => {
        expect(TTL.routes).toBe(5 * 60 * 1000);
        expect(TTL.departures).toBe(60 * 1000);
        expect(TTL.weather).toBe(5 * 60 * 1000);
        expect(TTL.tracker).toBe(30 * 1000);
    });
});

describe('getCached', () => {
    it('returns null for a missing key', () => {
        expect(getCached('nonexistent')).toBeNull();
    });

    it('returns stored data before expiry', () => {
        setCached('test', { value: 42 }, TTL.routes);
        expect(getCached('test')).toEqual({ value: 42 });
    });

    it('returns null and removes item after expiry', () => {
        // Store with a TTL already in the past
        const expired = JSON.stringify({ data: 'stale', expires: Date.now() - 1 });
        sessionStorage.setItem('test', expired);
        expect(getCached('test')).toBeNull();
        expect(sessionStorage.getItem('test')).toBeNull();
    });

    it('returns null for corrupt JSON', () => {
        sessionStorage.setItem('bad', 'not-json');
        expect(getCached('bad')).toBeNull();
    });
});

describe('setCached', () => {
    it('stores data retrievable by getCached', () => {
        setCached('key', [1, 2, 3], TTL.departures);
        expect(getCached('key')).toEqual([1, 2, 3]);
    });

    it('overwrites an existing entry', () => {
        setCached('key', 'first', TTL.routes);
        setCached('key', 'second', TTL.routes);
        expect(getCached('key')).toBe('second');
    });
});

describe('clearCached', () => {
    it('removes a stored entry', () => {
        setCached('key', 'data', TTL.tracker);
        clearCached('key');
        expect(getCached('key')).toBeNull();
    });

    it('does not throw for a key that does not exist', () => {
        expect(() => clearCached('ghost')).not.toThrow();
    });
});
