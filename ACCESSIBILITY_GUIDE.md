# Accessibility Features Guide

This comprehensive accessibility system provides both website accessibility settings and travel-specific accessibility options for users with different needs.

## Website Accessibility Settings

### 1. Display Settings
- **Color Modes**: 
  - Light Mode (default)
  - Dark Mode (for users who prefer darker colors)
  - High Contrast Mode (for users with visual impairments)
  
- **Text Size**: 
  - Adjustable font size from 12px to 24px
  - Scales all text proportionally
  
- **Animations**: 
  - Toggle to reduce animations and transitions
  - Respects user's motion preferences
  
- **Focus Indicators**: 
  - Standard focus indicators (default)
  - Enhanced focus indicators with larger outlines

### 2. Text Settings
- **Dyslexic-Friendly Font (OpenDyslexic)**: 
  - Alternative font designed specifically for users with dyslexia
  - Increases letter spacing for better readability
  
- **Line Spacing**:
  - Normal (1.5x)
  - Relaxed (2x)
  - Wide (2.5x)
  - Helps users with reading difficulties

### 3. Travel Accessibility Options
Located in the "Travel" tab of the Accessibility Settings modal. Users can specify:

- ♿ **Wheelchair Accessible**: Transit must support wheelchair users
- 👁️ **Visual Impairment**: Audio announcements and braille information
- 👂 **Hearing Impairment**: Visual displays and captioning
- 🚶 **Mobility Issues**: Accessible seating and handholds
- 🐕 **Service Animals**: Service animals allowed on board
- 🛗 **Raised Platforms**: Prefer raised platform stops
- 🚶 **Step-Free Access**: Zero-step boarding preferred
- 📏 **Minimize Walking**: Avoid long walking distances between connections

## Usage

### For Website Users
1. Click the **"♿ Accessibility"** button in the header menu bar
2. Select your preferred settings:
   - Adjust display settings (color mode, text size, animations)
   - Configure text preferences (font, line spacing)
   - Specify travel accessibility needs
3. Settings are automatically saved to your browser
4. Changes apply immediately across the entire website
5. Click **"Reset to Defaults"** to restore original settings

### For Developers: API Integration

#### Get Accessible Transit Routes
```javascript
import { fetchAccessibleTransit } from './api/routesApi';

const results = await fetchAccessibleTransit(
  'Manchester', 
  ['wheelchairAccess', 'visualImpairment'],
  'all' // 'bus', 'train', or 'all'
);
```

#### Get Accessibility Information
```javascript
import { fetchAccessibilityInfo } from './api/routesApi';

const info = await fetchAccessibilityInfo();
```

#### Using the Accessibility Context in Components
```javascript
import { useAccessibility } from '../context/AccessibilityContext';

function MyComponent() {
  const { settings, travelAccessibility, updateSettings } = useAccessibility();
  
  // Access current settings
  console.log(settings.colorMode); // 'light', 'dark', or 'high-contrast'
  console.log(travelAccessibility.wheelchairAccess); // true/false
  
  // Update settings
  updateSettings({ colorMode: 'dark', fontSize: 18 });
}
```

## Backend API Endpoints

### GET `/api/accessible-transit`
Returns transit options filtered by accessibility requirements.

**Query Parameters:**
- `location` (required): Departure location
- `accessibility` (optional): Comma-separated list of accessibility needs
- `mode` (optional): 'bus', 'train', or 'all' (default: 'all')

**Example:**
```
/api/accessible-transit?location=Manchester&accessibility=wheelchairAccess,visualImpairment&mode=bus
```

**Response:**
```json
{
  "location": "Manchester",
  "accessibility_filters_applied": ["wheelchairAccess", "visualImpairment"],
  "results": [...],
  "count": 5
}
```

### GET `/api/accessibility-info`
Returns general accessibility information about operators and features.

**Response:**
```json
{
  "accessibility_features": [...],
  "operators_with_features": {...},
  "feature_descriptions": {...}
}
```

## CSS Variables

The accessibility system uses CSS variables for theming. These can be used in custom styles:

```css
:root {
    /* Light mode (default) */
    --bg-primary: #ffffff;
    --text-primary: #1e293b;
    --accent-color: #2563eb;
}

[data-color-mode="dark"] {
    --bg-primary: #0f172a;
    --text-primary: #f1f5f9;
    --accent-color: #3b82f6;
}

[data-color-mode="high-contrast"] {
    --bg-primary: #ffffff;
    --text-primary: #000000;
    --accent-color: #0000ff;
}
```

## Browser Compatibility

- Modern browsers (Chrome, Firefox, Safari, Edge)
- Settings stored in localStorage
- Respects `prefers-reduced-motion` system setting
- OpenDyslexic font loaded from CDN

## Accessibility Standards

This implementation follows:
- WCAG 2.1 Level AA standards
- Web Content Accessibility Guidelines
- Best practices for color contrast
- Keyboard navigation support
- Screen reader compatibility

## Storage

All accessibility preferences are stored locally in the user's browser using localStorage:
- `a11y-settings`: Display, text, and motion preferences
- `travel-a11y`: Travel accessibility filters

## Performance

- Settings are applied with CSS only (minimal JavaScript)
- Respects reduced motion preferences to avoid performance issues
- Font loaded from CDN with fallback system fonts
- No impact on page load time

## Future Enhancements

Potential additions:
- Voice control support
- Advanced keyboard shortcuts customization
- Language selection
- Font size profiles for different conditions
- Export/import settings
- Cloud synchronization across devices
