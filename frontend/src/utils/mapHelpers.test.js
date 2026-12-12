// AI-assisted: Claude Sonnet 4.6, 2026-04-20
import { getMapPadding, safePopup } from './mapHelpers';

describe('getMapPadding', () => {
    afterEach(() => {
        Object.defineProperty(window, 'innerWidth', {
            configurable: true,
            writable: true,
            value: 1024,
        });
    });

    function setWidth(w) {
        Object.defineProperty(window, 'innerWidth', {
            configurable: true,
            writable: true,
            value: w,
        });
    }

    it('uses tight padding on narrow phone viewports', () => {
        setWidth(375);
        expect(getMapPadding()).toEqual({
            paddingTopLeft: [10, 10],
            paddingBottomRight: [10, 10],
        });
    });

    it('uses medium padding on tablet viewports', () => {
        setWidth(700);
        expect(getMapPadding()).toEqual({
            paddingTopLeft: [20, 20],
            paddingBottomRight: [20, 20],
        });
    });

    it('reserves desktop padding so the sidebar does not cover the map', () => {
        setWidth(1440);
        expect(getMapPadding()).toEqual({
            paddingTopLeft: [420, 50],
            paddingBottomRight: [50, 50],
        });
    });
});

describe('safePopup', () => {
    it('renders the stop name as bold text', () => {
        const el = safePopup('Lancaster', 'Platform 2');
        const bold = el.querySelector('b');
        expect(bold).not.toBeNull();
        expect(bold.textContent).toBe('Lancaster');
    });

    it('appends a subtitle on a new line when provided', () => {
        const el = safePopup('Lancaster', 'Platform 2');
        // <b>, <br>, text — three child nodes total.
        expect(el.childNodes.length).toBe(3);
        expect(el.childNodes[2].nodeType).toBe(Node.TEXT_NODE);
        expect(el.childNodes[2].textContent).toBe('Platform 2');
    });

    it('does not append a subtitle when none is provided', () => {
        const el = safePopup('Lancaster');
        expect(el.childNodes.length).toBe(1);
    });

    it('never injects HTML — a malicious name stays as text', () => {
        // The popup should resist XSS even if the name came from an
        // untrusted feed. textContent means the angle brackets survive
        // verbatim rather than being parsed into DOM.
        const el = safePopup('<img src=x onerror=alert(1)>', '');
        const bold = el.querySelector('b');
        expect(bold.textContent).toBe('<img src=x onerror=alert(1)>');
        expect(bold.innerHTML).not.toContain('<img');
        expect(el.querySelector('img')).toBeNull();
    });
});
