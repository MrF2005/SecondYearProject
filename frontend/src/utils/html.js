// Escape a string for safe insertion into innerHTML contexts
// (e.g. Leaflet popups built with template strings).
export function esc(str) {
    const el = document.createElement('span');
    el.textContent = String(str ?? '');
    return el.innerHTML;
}
