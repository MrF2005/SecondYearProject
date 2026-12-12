import { createContext, useState, useContext, useEffect } from 'react';

const AccessibilityContext = createContext();

export function AccessibilityProvider({ children }) {
    const [settings, setSettings] = useState(() => {
        const saved = localStorage.getItem('a11y-settings');
        return saved ? JSON.parse(saved) : {
            textSize: 'normal', // 'small', 'normal', 'large', 'x-large'
            colorMode: 'light', // 'light', 'dark', 'high-contrast'
            dyslexicFont: false,
            lineSpacing: 'normal', // 'normal', 'relaxed', 'wide'
            animationReduced: false,
            focusIndicator: 'standard', // 'standard', 'enhanced'
            fontSize: 16 // base font size in px
        };
    });

    const [travelAccessibility, setTravelAccessibility] = useState(() => {
        const saved = localStorage.getItem('travel-a11y');
        return saved ? JSON.parse(saved) : {
            wheelchairAccess: false,
            visualImpairment: false,
            hearingImpairment: false,
            mobilityIssues: false,
            serviceAnimal: false,
            preferLiftedStops: false,
            preferStepFreeAccess: false,
            avoidLongWalks: false
        };
    });

    // Save settings to localStorage
    useEffect(() => {
        localStorage.setItem('a11y-settings', JSON.stringify(settings));
        
        // Apply CSS variables and classes
        const root = document.documentElement;
        root.setAttribute('data-color-mode', settings.colorMode);
        root.setAttribute('data-text-size', settings.textSize);
        root.setAttribute('data-focus-indicator', settings.focusIndicator);
        
        if (settings.dyslexicFont) {
            root.classList.add('dyslexic-font');
        } else {
            root.classList.remove('dyslexic-font');
        }

        if (settings.animationReduced) {
            root.classList.add('reduce-motion');
        } else {
            root.classList.remove('reduce-motion');
        }

        // Set line spacing
        root.style.setProperty('--line-spacing', 
            settings.lineSpacing === 'normal' ? '1.5' : 
            settings.lineSpacing === 'relaxed' ? '2' : '2.5'
        );

        // Set font size
        root.style.setProperty('--base-font-size', `${settings.fontSize}px`);

    }, [settings]);

    useEffect(() => {
        localStorage.setItem('travel-a11y', JSON.stringify(travelAccessibility));
    }, [travelAccessibility]);

    const updateSettings = (newSettings) => {
        setSettings(prev => ({ ...prev, ...newSettings }));
    };

    const updateTravelAccessibility = (newFilters) => {
        setTravelAccessibility(prev => ({ ...prev, ...newFilters }));
    };

    const resetSettings = () => {
        setSettings({
            textSize: 'normal',
            colorMode: 'light',
            dyslexicFont: false,
            lineSpacing: 'normal',
            animationReduced: false,
            focusIndicator: 'standard',
            fontSize: 16
        });
    };

    const resetTravelAccessibility = () => {
        setTravelAccessibility({
            wheelchairAccess: false,
            visualImpairment: false,
            hearingImpairment: false,
            mobilityIssues: false,
            serviceAnimal: false,
            preferLiftedStops: false,
            preferStepFreeAccess: false,
            avoidLongWalks: false
        });
    };

    return (
        <AccessibilityContext.Provider
            value={{
                settings,
                travelAccessibility,
                updateSettings,
                updateTravelAccessibility,
                resetSettings,
                resetTravelAccessibility
            }}
        >
            {children}
        </AccessibilityContext.Provider>
    );
}

export function useAccessibility() {
    const context = useContext(AccessibilityContext);
    if (!context) {
        throw new Error('useAccessibility must be used within AccessibilityProvider');
    }
    return context;
}
