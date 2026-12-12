# Implementation Examples

This document demonstrates how to integrate the accessibility features into your components.

## 1. Using Accessibility Context in Components

### Basic Usage

```javascript
import { useAccessibility } from '../context/AccessibilityContext';

export default function MyComponent() {
    const { 
        settings, 
        travelAccessibility, 
        updateSettings, 
        updateTravelAccessibility,
        resetSettings,
        resetTravelAccessibility 
    } = useAccessibility();

    return (
        <div>
            <p>Current color mode: {settings.colorMode}</p>
            <p>Font size: {settings.fontSize}px</p>
            
            <button onClick={() => updateSettings({ colorMode: 'dark' })}>
                Switch to Dark Mode
            </button>
        </div>
    );
}
```

## 2. Adding Travel Accessibility Filters to Plan Journey

In your `PlanJourneyView.jsx`:

```javascript
import { useAccessibility } from '../context/AccessibilityContext';
import TravelAccessibilityFilters from './TravelAccessibilityFilters';
import { fetchAccessibleTransit } from '../api/routesApi';

export default function PlanJourneyView() {
    const { travelAccessibility } = useAccessibility();
    const [routes, setRoutes] = useState([]);

    const getAccessibleRoutes = async () => {
        // Get only the accessibility needs that are enabled
        const enabledNeeds = Object.entries(travelAccessibility)
            .filter(([_, value]) => value)
            .map(([key, _]) => key);

        if (enabledNeeds.length > 0) {
            try {
                const result = await fetchAccessibleTransit(
                    startPoint,
                    enabledNeeds,
                    'all'
                );
                setRoutes(result.results);
            } catch (error) {
                console.error('Error fetching accessible routes:', error);
            }
        }
    };

    return (
        <div>
            {/* Show active accessibility filters */}
            <TravelAccessibilityFilters />
            
            {/* Rest of your journey planning UI */}
            <button onClick={getAccessibleRoutes}>
                Find Accessible Routes
            </button>
            
            {/* Display filtered routes */}
            {routes.map(route => (
                <div key={route.id}>
                    {route.name}
                    {route.accessibility_features && (
                        <div>
                            Accessible features: {route.accessibility_features.join(', ')}
                        </div>
                    )}
                </div>
            ))}
        </div>
    );
}
```

## 3. Styling Components with Accessibility in Mind

### Responsive Text Sizing

```css
/* Automatically scales based on user's font size preference */
.my-content {
    font-size: var(--base-font-size);
    line-height: var(--line-spacing);
}

.my-heading {
    font-size: calc(var(--base-font-size) * 1.5);
}
```

### Color Mode Support

```css
/* Light mode (default) */
.my-card {
    background: var(--bg-primary);
    color: var(--text-primary);
    border: 1px solid var(--border-color);
}

/* Automatically handles dark and high contrast modes */
```

### Respecting Reduced Motion

```css
.my-animation {
    animation: slideIn 0.3s ease-out;
}

.reduce-motion .my-animation {
    animation: none;
}
```

## 4. Creating Accessible Buttons

```javascript
export default function AccessibleButton({ children, onClick }) {
    return (
        <button 
            onClick={onClick}
            className="accessible-btn"
            aria-label={children}
        >
            {children}
        </button>
    );
}
```

```css
.accessible-btn {
    padding: 0.75rem 1.5rem;
    background: var(--bg-secondary);
    color: var(--text-primary);
    border: 1px solid var(--border-color);
    border-radius: 6px;
    cursor: pointer;
    font-size: inherit;
    transition: all 0.2s;
}

.accessible-btn:hover {
    background: var(--bg-tertiary);
}

.accessible-btn:focus-visible {
    outline: 3px solid var(--accent-color);
    outline-offset: 2px;
}
```

## 5. Dynamic Font Loading for Dyslexic Users

The OpenDyslexic font is loaded automatically from the CSS when the user enables it. To add support for your own fonts:

```css
@font-face {
    font-family: 'MyAccessibleFont';
    src: url('/fonts/my-accessible-font.woff2') format('woff2');
}

.dyslexic-font {
    font-family: 'MyAccessibleFont', 'OpenDyslexic', sans-serif;
}
```

## 6. Using Travel Accessibility Filters

### In API Calls

```javascript
const accessibilityNeeds = [
    'wheelchairAccess',
    'visualImpairment',
    'hearingImpairment'
];

const params = new URLSearchParams({
    location: 'Manchester',
    accessibility: accessibilityNeeds.join(','),
    mode: 'all'
});

fetch(`/api/accessible-transit?${params}`)
    .then(res => res.json())
    .then(data => {
        console.log('Accessible transit options:', data.results);
    });
```

### Displaying Active Filters

```javascript
import TravelAccessibilityFilters from './TravelAccessibilityFilters';

export default function MyPage() {
    return (
        <div>
            <TravelAccessibilityFilters />
            {/* Your page content */}
        </div>
    );
}
```

## 7. Testing Accessibility Settings

### Manual Testing Checklist

- [ ] Test each color mode (light, dark, high contrast)
- [ ] Test text size scaling at min (12px) and max (24px)
- [ ] Verify dyslexic font loads and displays correctly
- [ ] Test keyboard navigation with enhanced focus indicators
- [ ] Verify reduced motion setting removes animations
- [ ] Check all interactive elements have proper focus states
- [ ] Test with screen reader
- [ ] Verify all settings persist after page reload

### Accessibility Debugging

```javascript
// Check current settings in browser console
const container = document.documentElement;
console.log('Color mode:', container.getAttribute('data-color-mode'));
console.log('Text size:', container.getAttribute('data-text-size'));
console.log('Font size:', container.style.getPropertyValue('--base-font-size'));
console.log('Line spacing:', container.style.getPropertyValue('--line-spacing'));
```

## 8. Backend Integration Example

### Creating an Accessible Transit Route

```python
from routes.accessibility_routes import accessibility_bp
from flask import Flask

app = Flask(__name__)
app.register_blueprint(accessibility_bp)

# Now you can call:
# GET /api/accessible-transit
# GET /api/accessibility-info
```

## 9. Advanced: Custom Accessibility Theme

```javascript
// In your component
const { settings, updateSettings } = useAccessibility();

// Create a custom preset
const customPreset = {
    colorMode: 'high-contrast',
    fontSize: 20,
    dyslexicFont: true,
    animationReduced: true,
    lineSpacing: 'wide'
};

// Apply all settings at once
Object.entries(customPreset).forEach(([key, value]) => {
    updateSettings({ [key]: value });
});
```

## 10. Browser DevTools Tips

### Apply Accessibility Settings for Testing

In Chrome DevTools Console:

```javascript
// Simulate dark mode
document.documentElement.setAttribute('data-color-mode', 'dark');

// Simulate high contrast
document.documentElement.setAttribute('data-color-mode', 'high-contrast');

// Simulate large text
document.documentElement.style.setProperty('--base-font-size', '24px');

// Simulate reduced motion
document.documentElement.classList.add('reduce-motion');

// Simulate dyslexic font
document.documentElement.classList.add('dyslexic-font');
```
