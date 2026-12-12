import { useState, useEffect } from 'react';
import { updatePreferences, updateLiveLocation, listSavedJourneys, deleteSavedJourney } from '../api/routesApi';
import { useAccessibility } from '../context/AccessibilityContext';

const LIVE_LOCATION_OPTIONS = [
    { value: '', label: 'Default (Lancaster & Preston)' },
    { value: 'Lancaster', label: 'Lancaster' },
    { value: 'Preston', label: 'Preston' },
    { value: 'Blackpool', label: 'Blackpool' },
    { value: 'Morecambe', label: 'Morecambe' },
    { value: 'Lancaster & Preston', label: 'Lancaster & Preston' },
];

function normalizeAccountPreferences(rawPreferences = {}) {
    const raw = rawPreferences && typeof rawPreferences === 'object' ? rawPreferences : {};
    return {
        dark_theme: !!(raw.dark_theme ?? raw.high_contrast),
        larger_text: !!raw.larger_text,
        dyslexic_font: !!(raw.dyslexic_font ?? raw.screen_reader_hints),
        wide_line_spacing: !!(raw.wide_line_spacing ?? raw.reduced_motion),
    };
}

function applyAccountPreferencesToAccessibility(accountPreferences, updateSettings) {
    const prefs = normalizeAccountPreferences(accountPreferences);
    updateSettings({
        colorMode: prefs.dark_theme ? 'dark' : 'light',
        fontSize: prefs.larger_text ? 20 : 16,
        dyslexicFont: prefs.dyslexic_font,
        lineSpacing: prefs.wide_line_spacing ? 'wide' : 'normal',
    });
}

export default function ProfileView({ user, onLogout, onUserUpdate, showNotification }) {
    const [preferences, setPreferences] = useState(normalizeAccountPreferences(user?.accessibility_preferences));
    const [liveLocation, setLiveLocation] = useState(user?.live_location || '');
    const [journeys, setJourneys] = useState([]);
    const [isLoadingJourneys, setIsLoadingJourneys] = useState(false);
    const [isSavingPreferences, setIsSavingPreferences] = useState(false);
    const [isSavingLocation, setIsSavingLocation] = useState(false);
    const { updateSettings } = useAccessibility();

    useEffect(() => {
        loadJourneys();
    }, []);

    useEffect(() => {
        setPreferences(normalizeAccountPreferences(user?.accessibility_preferences));
    }, [user?.accessibility_preferences]);

    useEffect(() => {
        applyAccountPreferencesToAccessibility(user?.accessibility_preferences, updateSettings);
    }, [user?.accessibility_preferences, updateSettings]);

    const loadJourneys = async () => {
        setIsLoadingJourneys(true);
        try {
            const data = await listSavedJourneys();
            setJourneys(Array.isArray(data) ? data : []);
        } catch (err) {
            showNotification(err.message, 'error');
        } finally {
            setIsLoadingJourneys(false);
        }
    };

    const handlePreferenceChange = (key) => {
        setPreferences(prev => ({
            ...prev,
            [key]: !prev[key],
        }));
    };

    const handleSavePreferences = async () => {
        setIsSavingPreferences(true);
        try {
            const payload = normalizeAccountPreferences(preferences);
            const data = await updatePreferences(payload);
            applyAccountPreferencesToAccessibility(data?.accessibility_preferences || payload, updateSettings);
            if (onUserUpdate && data?.accessibility_preferences) {
                onUserUpdate({ accessibility_preferences: data.accessibility_preferences });
            }
            showNotification('Preferences saved', 'success');
        } catch (err) {
            showNotification(err.message, 'error');
        } finally {
            setIsSavingPreferences(false);
        }
    };

    const handleSaveLiveLocation = async () => {
        setIsSavingLocation(true);
        try {
            const data = await updateLiveLocation(liveLocation);
            if (onUserUpdate) onUserUpdate({ live_location: data.live_location });
            showNotification('Live updates location saved', 'success');
        } catch (err) {
            showNotification(err.message, 'error');
        } finally {
            setIsSavingLocation(false);
        }
    };

    const handleDeleteJourney = async (journeyId) => {
        try {
            await deleteSavedJourney(journeyId);
            setJourneys(journeys.filter(j => j.id !== journeyId));
            showNotification('Journey deleted', 'success');
        } catch (err) {
            showNotification(err.message, 'error');
        }
    };

    const handleLogout = async () => {
        try {
            await onLogout();
            showNotification('Logged out successfully', 'success');
        } catch (err) {
            showNotification(err.message, 'error');
        }
    };

    return (
        <div style={{ padding: '1rem 0', maxHeight: '600px', overflowY: 'auto' }}>
            {/* Profile Section */}
            <div style={{ marginBottom: '2rem' }}>
                <h4 style={{ marginBottom: '0.5rem' }}>Profile</h4>
                <p style={{ fontSize: '0.875rem', marginBottom: '0.5rem' }}>
                    <strong>Email:</strong> {user?.email}
                </p>
                <p style={{ fontSize: '0.875rem', color: '#64748b' }}>
                    Member since {user?.created_at ? new Date(user.created_at).toLocaleDateString(undefined, { month: 'long', year: 'numeric' }) : 'N/A'}
                </p>
            </div>

            {/* Accessibility Preferences */}
            <div style={{ marginBottom: '2rem', paddingBottom: '1rem', borderBottom: '1px solid #e2e8f0' }}>
                <h4 style={{ marginBottom: '0.75rem' }}>Accessibility Preferences</h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                        <input
                            type="checkbox"
                            checked={preferences.dark_theme || false}
                            onChange={() => handlePreferenceChange('dark_theme')}
                        />
                        Dark Mode
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                        <input
                            type="checkbox"
                            checked={preferences.larger_text || false}
                            onChange={() => handlePreferenceChange('larger_text')}
                        />
                        Larger Text Size
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                        <input
                            type="checkbox"
                            checked={preferences.dyslexic_font || false}
                            onChange={() => handlePreferenceChange('dyslexic_font')}
                        />
                        Dyslexic-Friendly Font (OpenDyslexic)
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                        <input
                            type="checkbox"
                            checked={preferences.wide_line_spacing || false}
                            onChange={() => handlePreferenceChange('wide_line_spacing')}
                        />
                        Wide Line Spacing
                    </label>
                </div>
                <button
                    onClick={handleSavePreferences}
                    disabled={isSavingPreferences}
                    style={{
                        marginTop: '0.75rem',
                        padding: '0.5rem 1rem',
                        backgroundColor: '#10b981',
                        color: 'white',
                        border: 'none',
                        borderRadius: '0.375rem',
                        cursor: isSavingPreferences ? 'not-allowed' : 'pointer',
                        opacity: isSavingPreferences ? 0.6 : 1,
                        fontSize: '0.875rem',
                    }}
                >
                    {isSavingPreferences ? 'Saving...' : 'Save Preferences'}
                </button>
            </div>

            {/* Live Updates Location */}
            <div style={{ marginBottom: '2rem', paddingBottom: '1rem', borderBottom: '1px solid #e2e8f0' }}>
                <h4 style={{ marginBottom: '0.5rem' }}>Live Updates Location</h4>
                <p style={{ fontSize: '0.8rem', color: '#64748b', marginBottom: '0.5rem' }}>
                    Choose the default area shown in the Live Bus &amp; Rail Departures cards on the home page.
                </p>
                <select
                    value={liveLocation}
                    onChange={(e) => setLiveLocation(e.target.value)}
                    style={{
                        width: '100%',
                        padding: '0.5rem',
                        borderRadius: '0.375rem',
                        border: '1px solid #cbd5e1',
                        fontSize: '0.875rem',
                        backgroundColor: 'white',
                    }}
                >
                    {LIVE_LOCATION_OPTIONS.map(opt => (
                        <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                </select>
                <button
                    onClick={handleSaveLiveLocation}
                    disabled={isSavingLocation || liveLocation === (user?.live_location || '')}
                    style={{
                        marginTop: '0.75rem',
                        padding: '0.5rem 1rem',
                        backgroundColor: '#2563eb',
                        color: 'white',
                        border: 'none',
                        borderRadius: '0.375rem',
                        cursor: (isSavingLocation || liveLocation === (user?.live_location || '')) ? 'not-allowed' : 'pointer',
                        opacity: (isSavingLocation || liveLocation === (user?.live_location || '')) ? 0.6 : 1,
                        fontSize: '0.875rem',
                    }}
                >
                    {isSavingLocation ? 'Saving...' : 'Save Location'}
                </button>
            </div>

            {/* Saved Journeys */}
            <div style={{ marginBottom: '2rem', paddingBottom: '1rem', borderBottom: '1px solid #e2e8f0' }}>
                <h4 style={{ marginBottom: '0.75rem' }}>Saved Journeys ({journeys.length})</h4>
                {isLoadingJourneys ? (
                    <p style={{ fontSize: '0.875rem', color: '#64748b' }}>Loading journeys...</p>
                ) : journeys.length === 0 ? (
                    <p style={{ fontSize: '0.875rem', color: '#64748b' }}>No saved journeys yet</p>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        {journeys.map(journey => (
                            <div
                                key={journey.id}
                                style={{
                                    padding: '0.5rem',
                                    border: '1px solid #cbd5e1',
                                    borderRadius: '0.375rem',
                                    display: 'flex',
                                    justifyContent: 'space-between',
                                    alignItems: 'center',
                                    fontSize: '0.875rem',
                                }}
                            >
                                <div>
                                    <p style={{ fontWeight: 'bold', margin: 0 }}>
                                        {journey.label || `${journey.origin} → ${journey.destination}`}
                                    </p>
                                    <p style={{ margin: 0, color: '#64748b', fontSize: '0.75rem' }}>
                                        {journey.mode}
                                    </p>
                                </div>
                                <button
                                    onClick={() => handleDeleteJourney(journey.id)}
                                    style={{
                                        padding: '0.25rem 0.5rem',
                                        backgroundColor: '#ef4444',
                                        color: 'white',
                                        border: 'none',
                                        borderRadius: '0.25rem',
                                        cursor: 'pointer',
                                        fontSize: '0.75rem',
                                    }}
                                >
                                    Delete
                                </button>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Logout Button */}
            <button
                onClick={handleLogout}
                style={{
                    width: '100%',
                    padding: '0.5rem 1rem',
                    backgroundColor: '#ef4444',
                    color: 'white',
                    border: 'none',
                    borderRadius: '0.375rem',
                    cursor: 'pointer',
                    fontSize: '0.875rem',
                }}
            >
                Logout
            </button>
        </div>
    );
}
