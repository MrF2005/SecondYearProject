// AI-assisted: Claude Sonnet 4.6, 2026-04-20
import {
    getHistory,
    addToHistory,
    clearHistory,
} from './searchHistory';

beforeEach(() => localStorage.clear());

describe('getHistory', () => {
    it('returns an empty array when nothing is stored', () => {
        expect(getHistory()).toEqual([]);
    });

    it('returns previously stored values', () => {
        localStorage.setItem(
            'iln-search-history',
            JSON.stringify(['Lancaster', 'Preston']),
        );
        expect(getHistory()).toEqual(['Lancaster', 'Preston']);
    });

    it('returns an empty array when stored JSON is corrupt', () => {
        localStorage.setItem('iln-search-history', '{not json');
        expect(getHistory()).toEqual([]);
    });
});

describe('addToHistory', () => {
    it('prepends the new value', () => {
        addToHistory('Lancaster');
        addToHistory('Preston');
        expect(getHistory()).toEqual(['Preston', 'Lancaster']);
    });

    it('ignores empty and whitespace-only input', () => {
        addToHistory('');
        addToHistory('   ');
        expect(getHistory()).toEqual([]);
    });

    it('deduplicates: adding the same value moves it to the front', () => {
        addToHistory('Lancaster');
        addToHistory('Preston');
        addToHistory('Lancaster');
        expect(getHistory()).toEqual(['Lancaster', 'Preston']);
    });

    it('caps the list at five entries — oldest is dropped first', () => {
        ['A', 'B', 'C', 'D', 'E', 'F'].forEach(addToHistory);
        // Inserted in order, so "F" is newest; the cap drops "A".
        expect(getHistory()).toEqual(['F', 'E', 'D', 'C', 'B']);
    });
});

describe('clearHistory', () => {
    it('removes every stored entry', () => {
        addToHistory('Lancaster');
        clearHistory();
        expect(getHistory()).toEqual([]);
    });
});
