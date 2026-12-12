import { DEFAULT_COORDS } from '../data/locations';

// L is passed in so this module has no static Leaflet dependency,
// keeping Leaflet out of the main bundle (loaded dynamically by App.jsx).
export function addDefaultMarkers(L, map) {
    const labels = ['Lancaster', 'Preston', 'Blackpool'];
    return DEFAULT_COORDS.map((coord, i) =>
        L.marker(coord).addTo(map).bindPopup(`<b>${labels[i]}</b>`)
    );
}

export function getMapPadding() {
    const w = window.innerWidth;
    if (w <= 480) return { paddingTopLeft: [10, 10], paddingBottomRight: [10, 10] };
    if (w <= 768) return { paddingTopLeft: [20, 20], paddingBottomRight: [20, 20] };
    return { paddingTopLeft: [420, 50], paddingBottomRight: [50, 50] };
}

export function safePopup(name, subtitle) {
    const container = document.createElement('div');
    const bold = document.createElement('b');
    bold.textContent = name;
    container.appendChild(bold);
    if (subtitle) {
        container.appendChild(document.createElement('br'));
        container.appendChild(document.createTextNode(subtitle));
    }
    return container;
}
