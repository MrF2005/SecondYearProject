import { useState, useCallback } from 'react';
import { LOCATIONS } from '../data/locations';
import { useFilterState } from '../hooks/useFilterState';
import { fetchRoutes, addSavedJourney } from '../api/routesApi';
import { useAuth } from '../hooks/useAuth';
import { useStopSuggestions } from '../hooks/useStopSuggestions';
import { filterIcon, transferText, badgeLabel } from '../utils/routeUtils';
import SearchInput from './SearchInput';
import Modal from './Modal';
import BottomSheet from './BottomSheet';
import SkeletonCard from './SkeletonCard';
import TravelAccessibilityModal from './TravelAccessibilityModal';
import translations from '../translations';

export default function PlanJourneyView({ startPoint, setStartPoint, destination, setDestination, showNotification }) {
    const [travelDate, setTravelDate] = useState('');
    const [travelTime, setTravelTime] = useState('');
    const [isPlanningLoading, setIsPlanningLoading] = useState(false);
    const { activeFilters, toggleFilter } = useFilterState(['bus', 'train']);
    const [journeyResults, setJourneyResults] = useState(null);
    const [selectedModal, setSelectedModal] = useState(null);
    const [sortBy, setSortBy] = useState('recommended');
    const [formErrors, setFormErrors] = useState({ startPoint: '', destination: '' });
    const [language] = useState('en');
    const t = translations[language];
    const { isAuthenticated } = useAuth();

    const { suggestions: startSuggestions } = useStopSuggestions(startPoint, { fallback: LOCATIONS });
    const { suggestions: destSuggestions } = useStopSuggestions(destination, { fallback: LOCATIONS });

    const swapLocations = () => {
        const temp = startPoint;
        setStartPoint(destination);
        setDestination(temp);
    };

    const handlePlanJourney = useCallback(async () => {
        if (isPlanningLoading) return;
        
        const errors ={ startPoint : '', destination: ''};
        if (!startPoint) errors.startPoint = 'Please enter a starting point';
        if (!destination) errors.destination = 'Please enter a destination';

        if (errors.startPoint || errors.destination){
            setFormErrors(errors);
            return;
        }
        
        setFormErrors({ startPoint: '', destination : ''});
        setIsPlanningLoading(true);
        try {
            const results = await fetchRoutes(startPoint, destination, activeFilters, travelDate, travelTime);
            setJourneyResults(results);
            showNotification('Journey planned successfully', 'success');
        } catch (err) {
            showNotification('Failed to fetch routes. Is the server running?', 'error');
        } finally {
            setIsPlanningLoading(false);
        }
    }, [startPoint, destination, activeFilters, travelDate, travelTime, showNotification]);

    const handleShare = useCallback(async (e, route) => {
        e.stopPropagation();
        const text = `${startPoint} \u2192 ${destination}\n${route.departure} \u2013 ${route.arrival} (${route.duration})\n${route.price}`;
        if (navigator.share) {
            try { await navigator.share({ title: 'InterLinkNorth Journey', text, url: window.location.href }); }
            catch { /* user cancelled */ }
        } else {
            await navigator.clipboard.writeText(text);
            showNotification('Journey details copied to clipboard', 'success');
        }
    }, [startPoint, destination, showNotification]);

    const handleSaveJourney = useCallback(async (route) => {
        if (!isAuthenticated) {
            showNotification('Log in to save journeys', 'info');
            return;
        }
        const modes = Array.from(new Set((route?.steps || []).map(s => s.name).filter(Boolean))).join(', ');
        const payload = {
            origin: startPoint,
            destination: destination,
            mode: modes || activeFilters.join(', '),
            label: `${startPoint} \u2192 ${destination}`,
        };
        try {
            await addSavedJourney(payload);
            showNotification('Journey saved to your account', 'success');
        } catch (err) {
            showNotification(err?.message || 'Failed to save journey', 'error');
        }
    }, [isAuthenticated, startPoint, destination, activeFilters, showNotification]);

    const sortedResults = journeyResults ? [...journeyResults].sort((a, b) => {
        if (sortBy === 'fastest') return a.duration_mins - b.duration_mins;
        if (sortBy === 'cheapest') return parseFloat(a.price.slice(1)) - parseFloat(b.price.slice(1));
        if (sortBy === 'fewest-changes') return a.transfers - b.transfers;
        const order = { recommended: 0, fastest: 1 };
        return (order[a.badge] ?? 2) - (order[b.badge] ?? 2);
    }) : null;

    return (
        <div className="map-overlay">
            <div className="search-box" style={{padding: '20px',borderRadius: '16px'}}>
                <div className="section-title" style={{fontSize: '28px', fontWeight:700, marginBottom: '16px'}}>Plan Your Journey</div>
                <SearchInput label={t.from} placeholder={t.enterStartingPoint} icon={'\uD83D\uDCCD'} value={startPoint} onChange={(val) =>{setStartPoint(val); if (val) setFormErrors(prev => ({...prev, startPoint: ''}));}} suggestions={startSuggestions} style={formErrors.startPoint ? {borderColor: '#e53e3e'} :{}}
                />
                {formErrors.startPoint && (
                   <p style={{ color: '#e53e3e', fontSize: '13px', marginTop: '-2px', marginLeft: '4px'}}>
                       ⚠ {t.errorStartPoint}
                   </p>
                )}
                
                <button className="swap-btn" onClick={swapLocations} title="Swap locations">&#x21C5;</button>
                
              <SearchInput 
                label={t.to} 
                placeholder={t.enterDestination}
                icon={'\uD83C\uDFC1'} 
                value={destination} 
                onChange={(val) => {
                    setDestination(val); 
                    if (val) setFormErrors(prev => ({ ...prev, destination: ''}));
                }} 
                suggestions={destSuggestions}
                style={formErrors.destination ? { borderColor: '#e53e3e'} :{}}
              />
                {formErrors.destination && (
                  <p style={{ color: '#e53e3e', fontSize: '13px', marginTop: '-6px', marginLeft: '4px'}}>
                       ⚠ {t.errorDestination}
                   </p>
                )}
                <div className="datetime-row">
                    <div className="input-group">
                        <label className="input-label">Date</label>
                        <input type="date" className="datetime-input" value={travelDate} onChange={(e) => setTravelDate(e.target.value)} />
                    </div>
                    <div className="input-group">
                        <label className="input-label">Time</label>
                        <input type="time" className="datetime-input" value={travelTime} onChange={(e) => setTravelTime(e.target.value)} />
                    </div>
                </div>
                <div className="filter-options"style={{ marginTop: '8px' }}>
                    {['bus', 'train'].map(filter => (
                        <button key={filter} className={`filter-chip ${activeFilters.includes(filter) ? 'active' : ''}`} onClick={() => toggleFilter(filter)}>
                            {filterIcon(filter)} {filter.charAt(0).toUpperCase() + filter.slice(1)}
                        </button>
                    ))}
                    <button 
                        className="filter-chip accessibility-chip" 
                        onClick={() => setSelectedModal('travel-accessibility')}
                        title="Travel Accessibility Options"
                    >
                        ♿ Accessibility
                    </button>
                </div>
                <button className={`plan-btn ${isPlanningLoading ? 'loading' : ''}`} 
                        onClick={handlePlanJourney}
                        style={{
                           width: '100%',
                           padding:'12px',
                           borderRadius: '10px',
                           backgroundColor: '#2563eb',
                           color: 'white',
                           fontWeight: '600',
                           boarder: 'none',
                           cursor: isPlanningLoading ? 'not-allowed' : 'pointer',
                           opacity: isPlanningLoading ? 0.6 : 1
                        }}
                disabled={isPlanningLoading}
                onMouseOver={(e) => e.target.style.opacity = 0.9}
                onMouseOut={(e) => e.target.style.opacity = 1}
                >
                    {isPlanningLoading ? 'Planning...' : t.planMyJourney}
                </button>
            </div>

            {isPlanningLoading && (
                <div className="results-section">
                    <SkeletonCard lines={4} />
                    <SkeletonCard lines={4} />
                    <SkeletonCard lines={3} />
                </div>
            )}

            {sortedResults && (
                <div className="results-section" aria-live="polite" aria-atomic="true">
                    <div className="results-header">
                        <h3>{sortedResults.length} route{sortedResults.length !== 1 ? 's' : ''} found</h3>
                        <select className="sort-select" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                            <option value="recommended">Recommended</option>
                            <option value="fastest">Fastest</option>
                            <option value="cheapest">Cheapest</option>
                            <option value="fewest-changes">Fewest changes</option>
                        </select>
                    </div>
                    {sortedResults.map((route, idx) => (
                        <div key={route.id} className={`route-card ${route.badge === 'recommended' ? 'recommended' : ''}`} style={{animationDelay: `${idx * 0.1}s`}} onClick={() => setSelectedModal({ type: 'route-detail', data: route })}>
                            <div className="route-card-top">
                                <div>
                                    <span className="route-time">{route.departure} {'\u2192'} {route.arrival}</span>
                                    {route.badge && (
                                        <span className={`route-badge ${route.badge}`}>
                                            {badgeLabel(route.badge)}
                                        </span>
                                    )}
                                </div>
                                <div className="route-duration">
                                    <div className="duration-text">{route.duration}</div>
                                    <div className="transfers-text">{transferText(route.transfers)}</div>
                                </div>
                            </div>
                            <div className="route-steps">
                                {route.steps.map((step, sIdx) => (
                                    <span key={sIdx} style={{display: 'contents'}}>
                                        {sIdx > 0 && <span className="route-step-arrow">{'\u2192'}</span>}
                                        <div className="route-step">
                                            <span className="route-step-icon">{step.icon}</span>
                                            <span>{step.name}</span>
                                            <span style={{color: '#94a3b8'}}>({step.time})</span>
                                        </div>
                                    </span>
                                ))}
                            </div>
                            <div className="route-card-bottom">
                                <span className="route-price">{route.price}</span>
                                <span className={`status-badge ${route.status}`}>{route.status.replace('-', ' ')}</span>
                                <button className="share-btn" aria-label="Share this route" onClick={(e) => handleShare(e, route)}>{'\uD83D\uDCE4'}</button>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {selectedModal?.type === 'route-detail' && (
                <BottomSheet title="Route Details" onClose={() => setSelectedModal(null)}>
                    <div style={{padding: '1rem 0'}}>
                        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem'}}>
                            <div>
                                <h4>{startPoint} {'\u2192'} {destination}</h4>
                                <p style={{color: '#64748b', fontSize: '0.9rem', marginTop: '0.25rem'}}>
                                    {selectedModal.data.departure} – {selectedModal.data.arrival} ({selectedModal.data.duration})
                                </p>
                            </div>
                            <span className="route-price" style={{fontSize: '1.25rem'}}>{selectedModal.data.price}</span>
                        </div>
                        <h4 style={{fontSize: '0.95rem', marginBottom: '0.75rem', color: '#475569'}}>Journey steps</h4>
                        {selectedModal.data.steps.map((step, idx) => (
                            <div key={idx} className="detail-row">
                                <div className="step-number">{idx + 1}</div>
                                <div className="step-info">
                                    <div className="step-mode">{step.icon} {step.name}</div>
                                    <div className="step-desc">{step.desc}</div>
                                </div>
                                <div className="step-time">{step.time}</div>
                            </div>
                        ))}
                        <div style={{display: 'flex', gap: '0.75rem', marginTop: '1rem'}}>
                            <button className="plan-btn" onClick={() => handleSaveJourney(selectedModal.data)}>
                                Save Journey
                            </button>
                            <button className="plan-btn" style={{background: '#f1f5f9', color: '#1e293b'}} onClick={(e) => handleShare(e, selectedModal.data)}>
                                {'\uD83D\uDCE4'} Share
                            </button>
                        </div>
                    </div>
                </BottomSheet>
            )}

            {selectedModal === 'travel-accessibility' && (
                <Modal title="Travel Accessibility Options" onClose={() => setSelectedModal(null)}>
                    <TravelAccessibilityModal />
                </Modal>
            )}
        </div>
    );
}
