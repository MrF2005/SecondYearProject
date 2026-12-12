import { useState } from 'react';
import { useAccessibility } from '../context/AccessibilityContext';
import './AccessibilitySettings.css';

export default function AccessibilitySettings() {
    const { settings, updateSettings, resetSettings } = useAccessibility();
    const [activeTab, setActiveTab] = useState('display');

    return (
        <div className="accessibility-settings">
            <div className="a11y-tabs">
                <div className="a11y-tabs-nav">
                    <button
                        type="button"
                        className={`a11y-tab-btn${activeTab === 'display' ? ' active' : ''}`}
                        onClick={() => setActiveTab('display')}
                        aria-selected={activeTab === 'display'}
                        aria-controls="display"
                    >
                        Display
                    </button>
                    <button
                        type="button"
                        className={`a11y-tab-btn${activeTab === 'text' ? ' active' : ''}`}
                        onClick={() => setActiveTab('text')}
                        aria-selected={activeTab === 'text'}
                        aria-controls="text"
                    >
                        Text
                    </button>
                </div>

                {/* Display Tab */}
                <div className={`a11y-tab-content${activeTab === 'display' ? ' active' : ''}`} id="display" role="tabpanel" aria-hidden={activeTab !== 'display'}>
                    <h3>Display Settings</h3>
                    
                    <div className="a11y-setting">
                        <label>Color Mode</label>
                        <div className="a11y-button-group">
                            {['light', 'dark', 'high-contrast'].map(mode => (
                                <button
                                    key={mode}
                                    className={`a11y-mode-btn ${settings.colorMode === mode ? 'active' : ''}`}
                                    onClick={() => updateSettings({ colorMode: mode })}
                                    title={`${mode.charAt(0).toUpperCase() + mode.slice(1)} mode`}
                                >
                                    {mode === 'light' && '☀️ Light'}
                                    {mode === 'dark' && '🌙 Dark'}
                                    {mode === 'high-contrast' && '⚡ High Contrast'}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="a11y-setting">
                        <label>Text Size</label>
                        <div className="a11y-slider">
                            <span className="size-label small">A</span>
                            <input
                                type="range"
                                min="12"
                                max="24"
                                value={settings.fontSize}
                                onChange={(e) => updateSettings({ fontSize: parseInt(e.target.value) })}
                                className="a11y-range"
                            />
                            <span className="size-label large">A</span>
                        </div>
                        <div className="size-display">Font size: {settings.fontSize}px</div>
                    </div>

                    <div className="a11y-setting">
                        <label className="a11y-checkbox-label">
                            <input
                                type="checkbox"
                                checked={settings.animationReduced}
                                onChange={(e) => updateSettings({ animationReduced: e.target.checked })}
                            />
                            Reduce animations and transitions
                        </label>
                    </div>

                    <div className="a11y-setting">
                        <label className="a11y-checkbox-label">
                            <input
                                type="checkbox"
                                checked={settings.focusIndicator === 'enhanced'}
                                onChange={(e) => updateSettings({ focusIndicator: e.target.checked ? 'enhanced' : 'standard' })}
                            />
                            Enhanced focus indicators
                        </label>
                    </div>
                </div>

                {/* Text Tab */}
                <div className={`a11y-tab-content${activeTab === 'text' ? ' active' : ''}`} id="text" role="tabpanel" aria-hidden={activeTab !== 'text'}>
                    <h3>Text Settings</h3>
                    
                    <div className="a11y-setting">
                        <label className="a11y-checkbox-label">
                            <input
                                type="checkbox"
                                checked={settings.dyslexicFont}
                                onChange={(e) => updateSettings({ dyslexicFont: e.target.checked })}
                            />
                            Use dyslexic-friendly font (OpenDyslexic)
                        </label>
                        <p className="a11y-help-text">OpenDyslexic is designed to help with reading for people with dyslexia</p>
                    </div>

                    <div className="a11y-setting">
                        <label>Line Spacing</label>
                        <div className="a11y-button-group">
                            {['normal', 'relaxed', 'wide'].map(spacing => (
                                <button
                                    key={spacing}
                                    className={`a11y-spacing-btn ${settings.lineSpacing === spacing ? 'active' : ''}`}
                                    onClick={() => updateSettings({ lineSpacing: spacing })}
                                >
                                    {spacing === 'normal' && 'Normal'}
                                    {spacing === 'relaxed' && 'Relaxed'}
                                    {spacing === 'wide' && 'Wide'}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="a11y-preview">
                        <p>Preview: The quick brown fox jumps over the lazy dog. This text adjusts based on your settings.</p>
                    </div>
                </div>
            </div>

            <div className="a11y-actions">
                <button className="reset-btn" onClick={resetSettings}>
                    Reset to Defaults
                </button>
            </div>
        </div>
    );
}
