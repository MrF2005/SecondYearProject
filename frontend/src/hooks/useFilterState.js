import { useState } from 'react';

export function useFilterState(initial = []) {
    const [activeFilters, setActiveFilters] = useState(initial);
    const toggleFilter = (filter) =>
        setActiveFilters(prev =>
            prev.includes(filter) ? prev.filter(f => f !== filter) : [...prev, filter]
        );
    return { activeFilters, toggleFilter };
}
