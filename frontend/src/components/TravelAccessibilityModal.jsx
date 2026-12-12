import { useAccessibility } from '../context/AccessibilityContext';

export default function TravelAccessibilityModal() {
    const { travelAccessibility, updateTravelAccessibility, resetTravelAccessibility } = useAccessibility();

    return (
        <div className="travel-a11y-modal-content">
            <h3>Travel Accessibility Options</h3>
            <p className="a11y-help-text">Select the accessibility features that are important for your journey:</p>
            
            <div className="travel-a11y-grid">
                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.wheelchairAccess}
                            onChange={(e) => updateTravelAccessibility({ wheelchairAccess: e.target.checked })}
                        />
                        ♿ Wheelchair accessible
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.visualImpairment}
                            onChange={(e) => updateTravelAccessibility({ visualImpairment: e.target.checked })}
                        />
                        👁️ Accessible for visual impairment
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.hearingImpairment}
                            onChange={(e) => updateTravelAccessibility({ hearingImpairment: e.target.checked })}
                        />
                        👂 Accessible for hearing impairment
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.mobilityIssues}
                            onChange={(e) => updateTravelAccessibility({ mobilityIssues: e.target.checked })}
                        />
                        🚶 Accessible for mobility issues
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.serviceAnimal}
                            onChange={(e) => updateTravelAccessibility({ serviceAnimal: e.target.checked })}
                        />
                        🐕 Service animals welcome
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.preferLiftedStops}
                            onChange={(e) => updateTravelAccessibility({ preferLiftedStops: e.target.checked })}
                        />
                        🛗 Prefer raised platform stops
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.preferStepFreeAccess}
                            onChange={(e) => updateTravelAccessibility({ preferStepFreeAccess: e.target.checked })}
                        />
                        🚶 Prefer step-free access
                    </label>
                </div>

                <div className="a11y-setting">
                    <label className="a11y-checkbox-label">
                        <input
                            type="checkbox"
                            checked={travelAccessibility.avoidLongWalks}
                            onChange={(e) => updateTravelAccessibility({ avoidLongWalks: e.target.checked })}
                        />
                        📏 Avoid long walking distances
                    </label>
                </div>
            </div>

            <div className="a11y-actions">
                <button className="reset-btn" onClick={resetTravelAccessibility}>
                    Reset to Defaults
                </button>
            </div>
        </div>
    );
}
