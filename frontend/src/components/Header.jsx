import { useState, useRef, useEffect, useCallback } from 'react';

// Detect iOS (no beforeinstallprompt, needs manual Share-sheet install)
const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;

// Detect if already running as an installed PWA
const isStandalone =
    window.matchMedia('(display-mode: standalone)').matches ||
    window.navigator.standalone === true;

// Safari private mode throws on localStorage access — guard every call.
function safeLocalGet(key) {
    try { return localStorage.getItem(key); } catch { return null; }
}
function safeLocalSet(key, value) {
    try { localStorage.setItem(key, value); } catch { /* private mode */ }
}

export default function Header({ currentPage, setCurrentPage, onAccountClick, onAccessibilityClick, isAuthenticated, userEmail }) {
    const [menuOpen, setMenuOpen] = useState(false);
    const navRef = useRef(null);
    const hamburgerRef = useRef(null);

    // PWA install state: 'none' | 'installable' | 'installed'
    const [installState, setInstallState] = useState(() => {
        if (isStandalone) return 'installed';
        if (safeLocalGet('pwa-installed') === 'true') return 'installed';
        if (isIOS) return 'installable';
        return 'none';
    });
    const [installPrompt, setInstallPrompt] = useState(null);
    // Which hint is visible: null | 'ios-add' | 'remove'
    const [activeHint, setActiveHint] = useState(null);

    const closeMenu = useCallback(() => {
        setMenuOpen(false);
        setActiveHint(null);
    }, []);

    // Listen for Chrome/Android install prompt
    useEffect(() => {
        function handleBeforeInstallPrompt(e) {
            e.preventDefault();
            setInstallPrompt(e);
            setInstallState(prev => prev === 'installed' ? 'installed' : 'installable');
        }
        function handleAppInstalled() {
            setInstallState('installed');
            setInstallPrompt(null);
            safeLocalSet('pwa-installed', 'true');
        }
        window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
        window.addEventListener('appinstalled', handleAppInstalled);
        return () => {
            window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
            window.removeEventListener('appinstalled', handleAppInstalled);
        };
    }, []);

    // Close on click outside
    useEffect(() => {
        if (!menuOpen) return;
        function handleClickOutside(e) {
            if (
                navRef.current && !navRef.current.contains(e.target) &&
                hamburgerRef.current && !hamburgerRef.current.contains(e.target)
            ) {
                closeMenu();
            }
        }
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, [menuOpen, closeMenu]);

    // Close on Escape key
    useEffect(() => {
        if (!menuOpen) return;
        function handleEscape(e) {
            if (e.key === 'Escape') closeMenu();
        }
        document.addEventListener('keydown', handleEscape);
        return () => document.removeEventListener('keydown', handleEscape);
    }, [menuOpen, closeMenu]);

    // Close on resize past 768px
    useEffect(() => {
        function handleResize() {
            if (window.innerWidth > 768) closeMenu();
        }
        window.addEventListener('resize', handleResize);
        return () => window.removeEventListener('resize', handleResize);
    }, [closeMenu]);

    // Swipe left to close — with live translateX feedback during swipe
    useEffect(() => {
        if (!menuOpen || !navRef.current) return;
        const el = navRef.current;
        let startX = 0, startY = 0, dragging = false;

        function onTouchStart(e) {
            startX = e.touches[0].clientX;
            startY = e.touches[0].clientY;
            dragging = true;
            el.style.transition = 'none';
        }

        function onTouchMove(e) {
            if (!dragging) return;
            const dx = e.touches[0].clientX - startX;
            const dy = e.touches[0].clientY - startY;
            // Only track horizontal-dominant left swipes
            if (dx < 0 && Math.abs(dx) > Math.abs(dy)) {
                el.style.transform = `translateX(${dx}px)`;
                el.style.opacity = `${1 + dx / 200}`; // fade as it slides
            }
        }

        function onTouchEnd(e) {
            if (!dragging) return;
            dragging = false;
            const dx = e.changedTouches[0].clientX - startX;
            const dy = e.changedTouches[0].clientY - startY;
            el.style.transition = '';
            el.style.transform = '';
            el.style.opacity = '';
            // Close if swipe left > 60px and predominantly horizontal
            if (dx < -60 && Math.abs(dy) < Math.abs(dx)) {
                closeMenu();
            }
        }

        el.addEventListener('touchstart', onTouchStart, { passive: true });
        el.addEventListener('touchmove', onTouchMove, { passive: true });
        el.addEventListener('touchend', onTouchEnd, { passive: true });
        return () => {
            el.removeEventListener('touchstart', onTouchStart);
            el.removeEventListener('touchmove', onTouchMove);
            el.removeEventListener('touchend', onTouchEnd);
            el.style.transform = '';
            el.style.opacity = '';
            el.style.transition = '';
        };
    }, [menuOpen, closeMenu]);

    const navItems = [
        { id: 'home',       label: 'Home' },
        { id: 'plan',       label: 'Plan Journey' },
        { id: 'live-map',   label: 'Live Map' },
        { id: 'departures', label: 'Departures' },
        { id: 'alerts',     label: 'Alerts' },
    ];

    function handleNavClick(id) {
        setCurrentPage(id);
        closeMenu();
    }

    async function handleInstallClick() {
        if (installState === 'installed') {
            setActiveHint(prev => prev === 'remove' ? null : 'remove');
            return;
        }

        if (installPrompt) {
            // Chrome / Android — trigger native prompt
            await installPrompt.prompt();
            const { outcome } = await installPrompt.userChoice;
            if (outcome === 'accepted') {
                setInstallState('installed');
                safeLocalSet('pwa-installed', 'true');
            }
            setInstallPrompt(null);
        } else if (isIOS) {
            // iOS Safari — no API, show manual instructions
            setActiveHint(prev => prev === 'ios-add' ? null : 'ios-add');
        }
    }

    const showInstallButton = installState !== 'none';

    return (
        <header className="header">
            <div className="logo-container" onClick={() => { setCurrentPage('home'); closeMenu(); }}>
                <div className="logo">
                    <img src="/images/interlinknorth-logo-flowing-ribbons.svg" alt="InterLinkNorth Logo" style={{width:'100%', height:'100%'}} />
                </div>
                <div className="logo-text">
                    <div className="logo-title">
                        <span className="inter">Inter</span>
                        <span className="link">Link</span>
                        <span style={{color: '#1e293b'}}>North</span>
                    </div>
                    <div className="logo-subtitle">Connecting Your Journey</div>
                </div>
            </div>
            {/* Accessibility + Account buttons shown inline on mobile (nav-menu is hidden on mobile) */}
            <button className="accessibility-btn mobile-accessibility-btn" onClick={onAccessibilityClick} aria-label="Accessibility Settings">
                <span>♿</span>
            </button>
            <button className="account-btn mobile-account-btn" onClick={onAccountClick} aria-label="Account">
                <span>{'\uD83D\uDC64'}</span>
                <span>Account</span>
            </button>
            <button
                ref={hamburgerRef}
                className={`hamburger-btn${menuOpen ? ' open' : ''}`}
                onClick={() => setMenuOpen(prev => !prev)}
                aria-label={menuOpen ? 'Close menu' : 'Open menu'}
                aria-expanded={menuOpen}
            >
                <span className="hamburger-line" />
                <span className="hamburger-line" />
                <span className="hamburger-line" />
            </button>
            <nav ref={navRef} className={`nav-menu${menuOpen ? ' nav-menu--open' : ''}`}>
                {navItems.map(item => (
                    <a key={item.id} className={`nav-item ${currentPage === item.id ? 'active' : ''}`} onClick={() => handleNavClick(item.id)}>
                        {item.label}
                    </a>
                ))}

                {showInstallButton && (
                    <div className="install-btn-wrapper">
                        <button
                            className={`install-btn${installState === 'installed' ? ' install-btn--remove' : ''}`}
                            onClick={handleInstallClick}
                            aria-label={installState === 'installed' ? 'Remove from home screen' : 'Add to home screen'}
                        >
                            {installState === 'installed' ? '✕  Remove from Home Screen' : '⊕  Add to Home Screen'}
                        </button>

                        {activeHint === 'ios-add' && (
                            <p className="install-hint">
                                Tap the <strong>Share</strong> button ⎙ in Safari, then tap <strong>Add to Home Screen</strong>.
                            </p>
                        )}
                        {activeHint === 'remove' && (
                            <p className="install-hint">
                                {isIOS
                                    ? 'Press and hold the app icon on your home screen, then tap Remove App.'
                                    : 'Long-press the app icon on your home screen, then tap Uninstall.'}
                            </p>
                        )}
                    </div>
                )}

                <button className="accessibility-btn" onClick={() => { onAccessibilityClick(); closeMenu(); }} title="Accessibility Settings">
                    <span>♿</span>
                    <span>Accessibility</span>
                </button>
                <button className="account-btn" onClick={() => { onAccountClick(); closeMenu(); }}>
                    <span>{'\uD83D\uDC64'}</span>
                    <span>{isAuthenticated ? userEmail : 'Account'}</span>
                </button>
            </nav>
        </header>
    );
}
