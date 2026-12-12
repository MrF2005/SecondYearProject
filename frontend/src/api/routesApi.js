import { getCached, setCached, TTL } from '../utils/sessionCache';

export async function fetchRoutes(start, destination, activeFilters, date = '', time = '') {
    const filters = activeFilters.filter(f => f !== 'accessibility').join(',');
    const params = new URLSearchParams({ start, destination, filters });
    if (date) params.append('date', date);
    if (time) params.append('time', time);
    const cacheKey = `routes:${params}`;

    const cached = getCached(cacheKey);
    if (cached) return cached;

    const response = await fetch(`/api/routes?${params}`);
    if (!response.ok) throw new Error('Failed to fetch routes');
    const data = await response.json();
    setCached(cacheKey, data, TTL.routes);
    return data;
}

// === Weather API Functions ===

export async function fetchWeather(lat, lon) {
    const cacheKey = `weather:${lat.toFixed(2)},${lon.toFixed(2)}`;
    
    const cached = getCached(cacheKey);
    if (cached) return cached;

    const response = await fetch(`/api/weather?lat=${lat}&lon=${lon}`);
    if (!response.ok) throw new Error('Failed to fetch weather');
    const data = await response.json();
    
    const weatherData = {
        temp: data.temp,
        feels_like: data.feels_like,
        condition: data.condition,
        description: data.description,
        humidity: data.humidity,
        wind_speed: data.wind_speed,
        icon: data.icon,
        location: data.location,
    };
    
    setCached(cacheKey, weatherData, TTL.weather);
    return weatherData;
}

export async function fetchWeatherForecast(lat, lon, days = 5) {
    const cacheKey = `weather:forecast:${lat.toFixed(2)},${lon.toFixed(2)},${days}`;

    const cached = getCached(cacheKey);
    if (cached) return cached;

    const response = await fetch(`/api/weather/forecast?lat=${lat}&lon=${lon}&days=${days}`);
    if (!response.ok) throw new Error('Failed to fetch weather forecast');
    const data = await response.json();

    setCached(cacheKey, data, TTL.weather);
    return data;
}

// === Live Tracking API Functions ===

export async function fetchLiveTracker() {
    const cacheKey = 'tracker:live';
    
    const cached = getCached(cacheKey);
    if (cached) return cached;

    const response = await fetch('/api/live-tracker');
    if (!response.ok) throw new Error('Failed to fetch live tracker');
    const data = await response.json();
    
    setCached(cacheKey, data, TTL.tracker);
    return data;
}

export async function fetchBusLive(stopId) {
    const response = await fetch(`/api/bus/live/${encodeURIComponent(stopId)}`);
    if (!response.ok) throw new Error('Failed to fetch live bus data');
    return response.json();
}

// === Bus Stop Search Functions ===

export async function searchBusStops(query, type = null, locality = null) {
    const params = new URLSearchParams({ q: query });
    if (type) params.append('type', type);
    if (locality) params.append('locality', locality);
    
    const response = await fetch(`/api/bus/stops/search?${params}`);
    if (!response.ok) throw new Error('Failed to search bus stops');
    const data = await response.json();
    return data.stops || [];
}

export async function getBusStopLocalities() {
    const cacheKey = 'busStops:localities';
    const cached = getCached(cacheKey);
    if (cached) return cached;
    
    const response = await fetch('/api/bus/stops/localities');
    if (!response.ok) throw new Error('Failed to fetch localities');
    const data = await response.json();
    
    setCached(cacheKey, data.localities, TTL.static);
    return data.localities || [];
}

export async function fetchRailDepartures(stationCrs) {
    const response = await fetch(`/api/rail/departures/${stationCrs}`);
    if (!response.ok) throw new Error('Failed to fetch rail departures');
    return response.json();
}

export async function fetchRailLive(serviceId) {
    const response = await fetch(`/api/rail/live/${serviceId}`);
    if (!response.ok) throw new Error('Failed to fetch live train data');
    return response.json();
}

export async function fetchStompStatus() {
    const response = await fetch('/api/rail/stomp/status');
    if (!response.ok) throw new Error('Failed to fetch STOMP status');
    return response.json();
}

// === Account API Functions ===

export async function registerUser(email, password) {
    const response = await fetch('/api/account/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, password }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Registration failed');
    return data;
}

export async function loginUser(email, password) {
    const response = await fetch('/api/account/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, password }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Login failed');
    return data;
}

export async function logoutUser() {
    const response = await fetch('/api/account/logout', {
        method: 'POST',
        credentials: 'include',
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Logout failed');
    return data;
}

export async function getProfile() {
    const response = await fetch('/api/account/me', {
        method: 'GET',
        credentials: 'include',
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to fetch profile');
    return data;
}

export async function updatePreferences(preferences) {
    const response = await fetch('/api/account/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(preferences),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to update preferences');
    return data;
}

export async function updateLiveLocation(liveLocation) {
    const response = await fetch('/api/account/live-location', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ live_location: liveLocation }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to update live location');
    return data;
}

export async function listSavedJourneys() {
    const response = await fetch('/api/account/journeys', {
        method: 'GET',
        credentials: 'include',
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to fetch journeys');
    return data.journeys;
}

export async function addSavedJourney(journey) {
    const response = await fetch('/api/account/journeys', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(journey),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to save journey');
    return data;
}

export async function deleteSavedJourney(journeyId) {
    const response = await fetch(`/api/account/journeys/${journeyId}`, {
        method: 'DELETE',
        credentials: 'include',
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to delete journey');
    return data;
}
export async function fetchAccessibleTransit(location, accessibilityNeeds, mode = 'all') {
    const params = new URLSearchParams({ 
        location,
        mode,
        accessibility: accessibilityNeeds.join(',')
    });
    const response = await fetch(`/api/accessible-transit?${params}`);
    if (!response.ok) throw new Error('Failed to fetch accessible transit');
    return response.json();
}

export async function fetchAccessibilityInfo() {
    const response = await fetch('/api/accessibility-info');
    if (!response.ok) throw new Error('Failed to fetch accessibility info');
    return response.json();
}