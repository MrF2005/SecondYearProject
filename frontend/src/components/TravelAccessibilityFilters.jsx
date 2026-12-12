import { useAccessibility } from '../context/AccessibilityContext';
import './TravelAccessibilityFilters.css';

export default function TravelAccessibilityFilters() {
    const { travelAccessibility, updateTravelAccessibility } = useAccessibility();

    // Get active accessibility needs
    const activeNeeds = Object.entries(travelAccessibility)
        .filter(([_, value]) => value)
        .map(([key, _]) => key);

    if (activeNeeds.length === 0) {
        return (
            <div className="travel-a11y-info">
                <p>No travel accessibility requirements selected. Click "Accessibility Settings" to customize.</p>
            </div>
        );
    }

    const needLabels = {
        wheelchairAccess: '♿ Wheelchair Access',
        visualImpairment: '👁️ Visual Impairment',
        hearingImpairment: '👂 Hearing Impairment',
        mobilityIssues: '🚶 Mobility Issues',
        serviceAnimal: '🐕 Service Animals',
        preferLiftedStops: '🛗 Raised Platforms',
        preferStepFreeAccess: '🚶 Step-Free Access',
        avoidLongWalks: '📏 Minimize Walking'
    };

    return (
        <div className="travel-a11y-filters">
            <div className="travel-a11y-header">
                <h3>🔍 Travel Accessibility Filters Active</h3>
            </div>
            
            <div className="travel-a11y-tags">
                {activeNeeds.map(need => (
                    <span key={need} className="a11y-tag">
                        {needLabels[need]}
                        <button 
                            className="tag-remove"
                            onClick={() => updateTravelAccessibility({ [need]: false })}
                            title={`Remove ${needLabels[need]} filter`}
                        >
                            ✕
                        </button>
                    </span>
                ))}
            </div>

            <p className="travel-a11y-note">
                Transit options are being filtered to show only services that meet your accessibility requirements.
                <br />
                <button 
                    className="edit-link"
                    onClick={() => {
                        // This would trigger the accessibility settings modal
                        // For now, it's just a visual indicator
                    }}
                >
                    Modify preferences
                </button>
            </p>
        </div>
    );
}
