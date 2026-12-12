import { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react';
// Leaflet images are cheap asset references (just URLs); the heavy JS is imported dynamically below.
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';

import './App.css';
import { LOCATION_COORDS, DEFAULT_COORDS, MAP_PAGES } from './data/locations';
import { getMapPadding, safePopup, addDefaultMarkers } from './utils/mapHelpers';
import { useNetworkStatus } from './hooks/useNetworkStatus';
import { useAuth } from './hooks/useAuth';
import Notification from './components/Notification';
import Modal from './components/Modal';
import Header from './components/Header';
import BottomTabBar from './components/BottomTabBar';
import HomeView from './components/HomeView'; // eager — first paint
import LoginView from './components/LoginView';
import RegisterView from './components/RegisterView';
import ProfileView from './components/ProfileView';
import AccessibilitySettings from './components/AccessibilitySettings';

// Lazy-loaded views — each splits into its own chunk.
// Prefetched in the background after home mounts so navigation feels instant.
const PlanJourneyView     = lazy(() => import('./components/PlanJourneyView'));
const LiveMapView         = lazy(() => import('./components/LiveMapView'));
const DeparturesBoardView = lazy(() => import('./components/DeparturesBoardView'));
const AlertsView          = lazy(() => import('./components/AlertsView'));

export default function DesktopApp() {
    const [currentPage, setCurrentPage] = useState('home');
    const [startPoint, setStartPoint] = useState('');
    const [destination, setDestination] = useState('');
    const [notification, setNotification] = useState(null);
    const [selectedModal, setSelectedModal] = useState(null);
    const [mapLocked, setMapLocked] = useState(true);
    const [scrolled, setScrolled] = useState(false);
    const [isScrolling, setIsScrolling] = useState(false);
    const scrollTimerRef = useRef(null);
    const [leafletLoaded, setLeafletLoaded] = useState(false);

    const { isOnline } = useNetworkStatus();
    const [wasOffline, setWasOffline] = useState(false);
    const [accountView, setAccountView] = useState('login');

    const mapInstanceRef = useRef(null);
    const leafletRef = useRef(null);
    const markersRef = useRef([]);
    const routeLinesRef = useRef([]);

    const auth = useAuth();

    const showMap = MAP_PAGES.includes(currentPage);

    const showNotification = useCallback((message, type) => {
        setNotification({ message, type });
    }, []);

    useEffect(() => {
        const onScroll = () => {
            setScrolled(window.scrollY > 200);
            setIsScrolling(true);
            clearTimeout(scrollTimerRef.current);
            scrollTimerRef.current = setTimeout(() => setIsScrolling(false), 800);
        };
        window.addEventListener('scroll', onScroll, { passive: true });
        return () => {
            window.removeEventListener('scroll', onScroll);
            clearTimeout(scrollTimerRef.current);
        };
    }, []);

    useEffect(() => {
        if (!isOnline) { setWasOffline(true); return; }
        if (!wasOffline) return;
        const t = setTimeout(() => setWasOffline(false), 2500);
        return () => clearTimeout(t);
    }, [isOnline, wasOffline]);

    useEffect(() => {
        import('./components/PlanJourneyView');
        import('./components/LiveMapView');
        import('./components/DeparturesBoardView');
        import('./components/AlertsView');
    }, []);

    useEffect(() => {
        if (!mapInstanceRef.current) {
            import('leaflet').then(({ default: L }) => {
                leafletRef.current = L;

                delete L.Icon.Default.prototype._getIconUrl;
                L.Icon.Default.mergeOptions({
                    iconRetinaUrl: markerIcon2x,
                    iconUrl: markerIcon,
                    shadowUrl: markerShadow,
                });

                const map = L.map('map', {
                    dragging: false, touchZoom: false, doubleClickZoom: false,
                    scrollWheelZoom: false, boxZoom: false, keyboard: false, zoomControl: false
                }).setView([54.047, -2.801], 10);

                L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                    attribution: '\u00A9 OpenStreetMap contributors'
                }).addTo(map);

                markersRef.current = addDefaultMarkers(L, map);

                map.fitBounds(L.latLngBounds(DEFAULT_COORDS), { ...getMapPadding('home') });
                mapInstanceRef.current = map;
                setLeafletLoaded(true);
            });
        }
    }, []);

    useEffect(() => {
        if (mapInstanceRef.current && showMap) {
            setTimeout(() => mapInstanceRef.current.invalidateSize(), 0);
        }
    }, [currentPage, showMap]);

    useEffect(() => {
        const map = mapInstanceRef.current;
        if (!map) return;
        const handlers = [map.dragging, map.touchZoom, map.doubleClickZoom, map.scrollWheelZoom, map.boxZoom, map.keyboard];
        handlers.forEach(h => h && (mapLocked ? h.disable() : h.enable()));
    }, [mapLocked]);

    useEffect(() => {
        const L = leafletRef.current;
        const map = mapInstanceRef.current;
        if (!L || !map) return;

        markersRef.current.forEach(m => map.removeLayer(m));
        markersRef.current = [];
        routeLinesRef.current.forEach(l => map.removeLayer(l));
        routeLinesRef.current = [];

        const startCoord = LOCATION_COORDS[startPoint];
        const destCoord = LOCATION_COORDS[destination];

        const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        const flyOrFit = (bounds, opts) =>
            reducedMotion ? map.fitBounds(bounds, opts) : map.flyToBounds(bounds, opts);

        if (startCoord && destCoord) {
            const m1 = L.marker(startCoord).addTo(map).bindPopup(safePopup(startPoint, 'Start'));
            const m2 = L.marker(destCoord).addTo(map).bindPopup(safePopup(destination, 'Destination'));
            markersRef.current = [m1, m2];
            const line = L.polyline([startCoord, destCoord], { color: '#2563eb', weight: 4, opacity: 0.8, dashArray: '10, 10' }).addTo(map);
            routeLinesRef.current = [line];
            flyOrFit(L.latLngBounds([startCoord, destCoord]), { ...getMapPadding(currentPage), duration: 1.5 });
        } else if (startCoord) {
            const m = L.marker(startCoord).addTo(map).bindPopup(safePopup(startPoint)).openPopup();
            markersRef.current = [m];
            flyOrFit(L.latLngBounds([startCoord, startCoord]), { ...getMapPadding(currentPage), maxZoom: 10, duration: 1.5 });
        } else if (destCoord) {
            const m = L.marker(destCoord).addTo(map).bindPopup(safePopup(destination)).openPopup();
            markersRef.current = [m];
            flyOrFit(L.latLngBounds([destCoord, destCoord]), { ...getMapPadding(currentPage), maxZoom: 10, duration: 1.5 });
        } else {
            markersRef.current = addDefaultMarkers(L, map);
            map.fitBounds(L.latLngBounds(DEFAULT_COORDS), { ...getMapPadding(currentPage) });
        }
    }, [startPoint, destination, currentPage, leafletLoaded]);

    const handleAccountClick = () => {
        if (auth.isAuthenticated) {
            setAccountView('profile');
        } else {
            setAccountView('login');
        }
        setSelectedModal('account');
    };

    const handleModalClose = () => {
        setSelectedModal(null);
        setAccountView('login');
    };

    return (
        <div className="app-container">
            {notification && (
                <Notification message={notification.message} type={notification.type} onClose={() => setNotification(null)} />
            )}

            <Header
                currentPage={currentPage}
                setCurrentPage={setCurrentPage}
                onAccountClick={handleAccountClick}
                onAccessibilityClick={() => setSelectedModal('accessibility')}
                isAuthenticated={auth.isAuthenticated}
                userEmail={auth.user?.email}
            />

            {(!isOnline || wasOffline) && (
                <div className={`network-banner${isOnline ? ' network-banner--online' : ''}`} role="status" aria-live="polite">
                    {isOnline ? 'Back online' : "You're offline \u2014 showing cached data"}
                </div>
            )}

            <div className={`main-content${showMap ? '' : ' content-view'}`}>
                <div className="map-container" style={{display: showMap ? 'block' : 'none'}}>
                    <div id="map"></div>
                    <button
                        className={`map-lock-btn${mapLocked ? ' locked' : ' unlocked'}`}
                        onClick={() => setMapLocked(prev => !prev)}
                        aria-label={mapLocked ? 'Unlock map interaction' : 'Lock map interaction'}
                        title={mapLocked ? 'Tap to unlock map' : 'Tap to lock map'}
                    >
                        {mapLocked ? '\uD83D\uDD12' : '\uD83D\uDD13'}
                    </button>
                </div>

                <div key={currentPage} className={`view-enter${!showMap ? ' view-enter--slide' : ''}`}>
                    {currentPage === 'home' && <HomeView user={auth.user} startPoint={startPoint} setStartPoint={setStartPoint} destination={destination} setDestination={setDestination} setCurrentPage={setCurrentPage} showNotification={showNotification} />}
                    <Suspense fallback={<div className="view-loading" aria-label="Loading page" />}>
                        {currentPage === 'plan'       && <PlanJourneyView startPoint={startPoint} setStartPoint={setStartPoint} destination={destination} setDestination={setDestination} showNotification={showNotification} />}
                        {currentPage === 'live-map'   && <LiveMapView mapRef={mapInstanceRef} leafletRef={leafletRef} />}
                        {currentPage === 'departures' && <DeparturesBoardView />}
                        {currentPage === 'alerts'     && <AlertsView />}
                    </Suspense>
                </div>
            </div>

            <BottomTabBar currentPage={currentPage} onNavigate={setCurrentPage} />

            {scrolled && (
                <button
                    className={`scroll-top-btn${isScrolling ? ' scroll-top-btn--scrolling' : ''}`}
                    onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
                    aria-label="Scroll to top"
                >
                    {'\u2191'}
                </button>
            )}

            {selectedModal === 'account' && (
                <Modal title="Account" onClose={handleModalClose}>
                    {auth.isAuthenticated ? (
                        <ProfileView
                            user={auth.user}
                            onLogout={auth.logout}
                            onUserUpdate={(patch) => auth.setUser(prev => prev ? { ...prev, ...patch } : prev)}
                            showNotification={showNotification}
                        />
                    ) : accountView === 'login' ? (
                        <LoginView
                            onLoginSuccess={auth.login}
                            onSwitchToRegister={() => setAccountView('register')}
                            showNotification={showNotification}
                        />
                    ) : (
                        <RegisterView
                            onRegisterSuccess={auth.register}
                            onSwitchToLogin={() => setAccountView('login')}
                            showNotification={showNotification}
                        />
                    )}
                </Modal>
            )}

            {selectedModal === 'accessibility' && (
                <Modal title="Accessibility Settings" onClose={() => setSelectedModal(null)}>
                    <AccessibilitySettings />
                </Modal>
            )}
        </div>
    );
}
