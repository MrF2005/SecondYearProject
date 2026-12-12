import { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';

import './mobile.css';
import { DEFAULT_COORDS } from '../data/locations';
import { addDefaultMarkers } from '../utils/mapHelpers';
import { useAuth } from '../hooks/useAuth';
import { useNetworkStatus } from '../hooks/useNetworkStatus';
import Notification from '../components/Notification';
import Modal from '../components/Modal';
import LoginView from '../components/LoginView';
import RegisterView from '../components/RegisterView';
import ProfileView from '../components/ProfileView';
import AccessibilitySettings from '../components/AccessibilitySettings';
import { useAccessibility } from '../context/AccessibilityContext';
import PersistentBottomSheet from './PersistentBottomSheet';

const MobileHomeView       = lazy(() => import('./views/MobileHomeView'));
const MobileDeparturesView = lazy(() => import('./views/MobileDeparturesView'));
const MobileLiveMapView    = lazy(() => import('./views/MobileLiveMapView'));
const MobilePlanView       = lazy(() => import('./views/MobilePlanView'));
const MobileAlertsView     = lazy(() => import('./views/MobileAlertsView'));

export default function MobileShell() {
    const { settings } = useAccessibility();
    const [currentTab, setCurrentTab] = useState('home');
    const [snap, setSnap] = useState('mid');
    const [refreshKey, setRefreshKey] = useState(0);
    const [notification, setNotification] = useState(null);
    const [selectedModal, setSelectedModal] = useState(null);
    const [accessibilityModalOpen, setAccessibilityModalOpen] = useState(false);
    const [accountView, setAccountView] = useState('login');
    const [leafletLoaded, setLeafletLoaded] = useState(false);

    const mapDivRef = useRef(null);
    const mapInstanceRef = useRef(null);
    const leafletRef = useRef(null);
    const defaultMarkersRef = useRef([]);

    const auth = useAuth();
    const { isOnline } = useNetworkStatus();
    const [wasOffline, setWasOffline] = useState(false);

    const showNotification = useCallback((message, type) => {
        setNotification({ message, type });
    }, []);

    // Offline banner
    useEffect(() => {
        if (!isOnline) { setWasOffline(true); return; }
        if (!wasOffline) return;
        const t = setTimeout(() => setWasOffline(false), 2500);
        return () => clearTimeout(t);
    }, [isOnline, wasOffline]);

    // Initialise Leaflet map once — full-screen background canvas
    useEffect(() => {
        if (mapInstanceRef.current || !mapDivRef.current) return;
        import('leaflet').then(({ default: L }) => {
            leafletRef.current = L;

            delete L.Icon.Default.prototype._getIconUrl;
            L.Icon.Default.mergeOptions({
                iconRetinaUrl: markerIcon2x,
                iconUrl: markerIcon,
                shadowUrl: markerShadow,
            });

            const map = L.map(mapDivRef.current, {
                dragging: true,
                touchZoom: true,
                doubleClickZoom: false,
                scrollWheelZoom: false,
                boxZoom: false,
                keyboard: false,
                zoomControl: false,
            }).setView([54.047, -2.801], 10);

            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '\u00A9 OpenStreetMap contributors',
            }).addTo(map);

            defaultMarkersRef.current = addDefaultMarkers(L, map);
            map.fitBounds(L.latLngBounds(DEFAULT_COORDS), { paddingTopLeft: [20, 80], paddingBottomRight: [20, 140] });

            mapInstanceRef.current = map;
            setLeafletLoaded(true);
        });
    }, []);

    const handleTabChange = useCallback((tabId) => {
        setCurrentTab(tabId);
        if (tabId === 'live-map') {
            setSnap('peek');
        } else if (snap === 'peek') {
            setSnap('mid');
        }
    }, [snap]);

    const handleAccountClick = () => {
        setAccountView(auth.isAuthenticated ? 'profile' : 'login');
        setSelectedModal('account');
    };

    const handleAccessibilityClick = () => {
        setAccessibilityModalOpen(true);
    };

    return (
        <div
            className="mobile-shell"
            data-color-mode={settings.colorMode}
            data-text-size={settings.textSize}
            data-focus-indicator={settings.focusIndicator}
        >
            {notification && (
                <Notification
                    message={notification.message}
                    type={notification.type}
                    onClose={() => setNotification(null)}
                />
            )}

            {/* Full-screen Leaflet map — always mounted as the background canvas */}
            <div ref={mapDivRef} className="mobile-map-bg" />

            {/* Floating top bar */}
            <div className="mobile-top-bar">
                <div
                    className="mobile-top-bar-logo"
                    role="button"
                    tabIndex={0}
                    onClick={() => { handleTabChange('home'); setRefreshKey(k => k + 1); }}
                    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { handleTabChange('home'); setRefreshKey(k => k + 1); } }}
                    aria-label="Go to home and refresh"
                    style={{ cursor: 'pointer' }}
                >
                    <img src="/images/interlinknorth-logo-flowing-ribbons.svg" alt="InterLinkNorth Logo" className="mobile-top-bar-logo-img" />
                    <div className="mobile-top-bar-logo-text">
                        <span className="inter">Inter</span><span className="link">Link</span>North
                    </div>
                </div>
                <div className="mobile-top-bar-actions">
                    <button
                        className="mobile-top-bar-accessibility"
                        onClick={handleAccessibilityClick}
                        aria-label="Accessibility Settings"
                    >
                        ♿
                    </button>
                    <button
                        className="mobile-top-bar-account"
                        onClick={handleAccountClick}
                        aria-label={auth.isAuthenticated ? 'My account' : 'Sign in'}
                    >
                        {auth.isAuthenticated ? '👤' : '🔐'}
                    </button>
                </div>
            </div>

            {/* Network status banner */}
            {(!isOnline || wasOffline) && (
                <div
                    className={`network-banner${isOnline ? ' network-banner--online' : ''}`}
                    role="status"
                    aria-live="polite"
                >
                    {isOnline ? 'Back online' : "You're offline \u2014 showing cached data"}
                </div>
            )}

            {/* Persistent bottom sheet — navigation + content */}
            <PersistentBottomSheet
                snap={snap}
                onSnapChange={setSnap}
                currentTab={currentTab}
                onTabChange={handleTabChange}
            >
                <Suspense fallback={<div className="sheet-loading" aria-label="Loading" />}>
                    {currentTab === 'home' && (
                        <MobileHomeView
                            showNotification={showNotification}
                            setCurrentTab={handleTabChange}
                            refreshKey={refreshKey}
                        />
                    )}
                    {currentTab === 'departures' && (
                        <MobileDeparturesView showNotification={showNotification} />
                    )}
                    {currentTab === 'live-map' && (
                        <MobileLiveMapView
                            mapInstance={mapInstanceRef.current}
                            L={leafletRef.current}
                            leafletLoaded={leafletLoaded}
                            defaultMarkersRef={defaultMarkersRef}
                            onSnapChange={setSnap}
                        />
                    )}
                    {currentTab === 'plan' && (
                        <MobilePlanView showNotification={showNotification} />
                    )}
                    {currentTab === 'alerts' && (
                        <MobileAlertsView />
                    )}
                </Suspense>
            </PersistentBottomSheet>

            {/* Account modal */}
            {selectedModal === 'account' && (
                <Modal
                    title="Account"
                    onClose={() => { setSelectedModal(null); setAccountView('login'); }}
                >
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

            {accessibilityModalOpen && (
                <Modal
                    title="Accessibility Settings"
                    onClose={() => setAccessibilityModalOpen(false)}
                >
                    <AccessibilitySettings />
                </Modal>
            )}
        </div>
    );
}
