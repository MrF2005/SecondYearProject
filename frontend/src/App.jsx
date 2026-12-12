import { lazy, Suspense } from 'react';
import { useIsMobile } from './hooks/useIsMobile';
import DesktopApp from './DesktopApp';
import { AccessibilityProvider } from './context/AccessibilityContext';

const MobileShell = lazy(() => import('./mobile/MobileShell'));

export default function App() {
    const { isMobile } = useIsMobile();
    return (
        <AccessibilityProvider>
            {isMobile ? (
                <Suspense fallback={null}>
                    <MobileShell />
                </Suspense>
            ) : (
                <DesktopApp />
            )}
        </AccessibilityProvider>
    );
}
