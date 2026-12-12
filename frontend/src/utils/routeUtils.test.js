// AI-assisted: Claude Sonnet 4.6, 2026-04-20
import {
    TRANSPORT_ICONS,
    transportIcon,
    FILTER_ICONS,
    filterIcon,
    transferText,
    badgeLabel,
} from './routeUtils';

describe('transportIcon', () => {
    it('returns the bus glyph for "bus"', () => {
        expect(transportIcon('bus')).toBe(TRANSPORT_ICONS.bus);
    });

    it('returns the train glyph for "train"', () => {
        expect(transportIcon('train')).toBe(TRANSPORT_ICONS.train);
    });

    it('returns the combined glyph for "mixed"', () => {
        expect(transportIcon('mixed')).toBe(TRANSPORT_ICONS.mixed);
    });

    it('falls back to the bus glyph for unknown modes', () => {
        expect(transportIcon('tram')).toBe(TRANSPORT_ICONS.bus);
        expect(transportIcon(undefined)).toBe(TRANSPORT_ICONS.bus);
    });
});

describe('filterIcon', () => {
    it('maps known filter keys to their glyphs', () => {
        expect(filterIcon('bus')).toBe(FILTER_ICONS.bus);
        expect(filterIcon('train')).toBe(FILTER_ICONS.train);
        expect(filterIcon('accessibility')).toBe(FILTER_ICONS.accessibility);
    });

    it('returns an empty string for unknown filters', () => {
        expect(filterIcon('unknown')).toBe('');
    });
});

describe('transferText', () => {
    it('returns "Direct" when there are no transfers', () => {
        expect(transferText(0)).toBe('Direct');
    });

    it('returns singular "change" for one transfer', () => {
        expect(transferText(1)).toBe('1 change');
    });

    it('returns plural "changes" for multiple transfers', () => {
        expect(transferText(2)).toBe('2 changes');
        expect(transferText(4)).toBe('4 changes');
    });
});

describe('badgeLabel', () => {
    it('formats the recommended badge', () => {
        expect(badgeLabel('recommended')).toBe('Recommended');
    });

    it('falls back to "Fastest" for any other badge value', () => {
        expect(badgeLabel('fastest')).toBe('Fastest');
        expect(badgeLabel(undefined)).toBe('Fastest');
    });
});
