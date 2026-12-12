import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

const FALLBACK_CENTER = [54.047, -2.801]; // Lancaster

export default function DeparturesBackdrop() {
    const containerRef = useRef(null);
    const [vehicles, setVehicles] = useState([]);
    const [mounted, setMounted] = useState(false);

    useEffect(() => { setMounted(true); }, []);

    useEffect(() => {
        if (!mounted) return;
        let cancelled = false;
        let map = null;

        import('leaflet').then(({ default: L }) => {
            if (cancelled || !containerRef.current) return;

            map = L.map(containerRef.current, {
                dragging: false,
                touchZoom: false,
                doubleClickZoom: false,
                scrollWheelZoom: false,
                boxZoom: false,
                keyboard: false,
                zoomControl: false,
                attributionControl: false,
                tap: false,
            }).setView(FALLBACK_CENTER, 13);

            L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
                subdomains: 'abcd',
                maxZoom: 19,
            }).addTo(map);

            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(
                    (pos) => {
                        if (cancelled || !map) return;
                        map.setView([pos.coords.latitude, pos.coords.longitude], 14);
                    },
                    () => {},
                    { timeout: 5000, maximumAge: 300000 }
                );
            }
        });

        return () => {
            cancelled = true;
            if (map) map.remove();
        };
    }, [mounted]);

    useEffect(() => {
        if (!mounted) return;
        const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        if (reduced) return;

        let timer;
        const spawn = () => {
            const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
            setVehicles(v => [...v, {
                id,
                type: Math.random() < 0.5 ? 'bus' : 'train',
                fromLeft: Math.random() < 0.5,
                topPct: 8 + Math.random() * 80,
                duration: 14 + Math.random() * 10,
            }]);
            timer = setTimeout(spawn, 12500 + Math.random() * 25000);
        };
        timer = setTimeout(spawn, 2000);
        return () => clearTimeout(timer);
    }, [mounted]);

    const removeVehicle = (id) => setVehicles(v => v.filter(x => x.id !== id));

    if (!mounted) return null;

    return createPortal(
        <div className="dep-backdrop" aria-hidden="true">
            <div ref={containerRef} className="dep-backdrop-map" />
            <div className="dep-backdrop-overlay" />
            <div className="dep-backdrop-vehicles">
                {vehicles.map(v => (
                    <span
                        key={v.id}
                        className={`dep-vehicle ${v.fromLeft ? 'from-left' : 'from-right'}`}
                        style={{
                            top: `${v.topPct}%`,
                            animationDuration: `${v.duration}s`,
                        }}
                        onAnimationEnd={() => removeVehicle(v.id)}
                    >
                        {v.type === 'bus' ? '\uD83D\uDE8C' : '\uD83D\uDE86'}
                    </span>
                ))}
            </div>
        </div>,
        document.body
    );
}
