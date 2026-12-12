import { useState, useEffect, useCallback } from 'react';
import { registerUser, loginUser, logoutUser, getProfile } from '../api/routesApi';

export function useAuth() {
    const [user, setUser] = useState(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState(null);

    // On mount, check if a valid session cookie already exists
    useEffect(() => {
        getProfile()
            .then(data => setUser({
                ...data.user,
                accessibility_preferences: data.accessibility_preferences || {},
                saved_journeys: data.saved_journeys || [],
                live_location: data.live_location || '',
            }))
            .catch(() => setUser(null))
            .finally(() => setIsLoading(false));
    }, []);

    const register = useCallback(async (email, password) => {
        setIsLoading(true);
        setError(null);
        try {
            const data = await registerUser(email, password);
            setIsLoading(false);
            return data;
        } catch (err) {
            setError(err.message);
            setIsLoading(false);
            throw err;
        }
    }, []);

    const login = useCallback(async (email, password) => {
        setIsLoading(true);
        setError(null);
        try {
            const data = await loginUser(email, password);
            const profile = await getProfile();
            setUser({
                ...profile.user,
                accessibility_preferences: profile.accessibility_preferences || {},
                saved_journeys: profile.saved_journeys || [],
                live_location: profile.live_location || '',
            });
            setIsLoading(false);
            return data;
        } catch (err) {
            setError(err.message);
            setIsLoading(false);
            throw err;
        }
    }, []);

    const logout = useCallback(async () => {
        setIsLoading(true);
        setError(null);
        try {
            await logoutUser();
            setUser(null);
            setIsLoading(false);
        } catch (err) {
            setError(err.message);
            setIsLoading(false);
            throw err;
        }
    }, []);

    const isAuthenticated = !!user;

    return {
        user,
        isAuthenticated,
        isLoading,
        error,
        register,
        login,
        logout,
        setUser,
        setError,
    };
}
