const KEY = 'iln-search-history';
const MAX = 5;

export function getHistory() {
    try { return JSON.parse(localStorage.getItem(KEY) || '[]'); }
    catch { return []; }
}

export function addToHistory(value) {
    if (!value || !value.trim()) return;
    const history = getHistory().filter(h => h !== value);
    history.unshift(value);
    localStorage.setItem(KEY, JSON.stringify(history.slice(0, MAX)));
}

export function clearHistory() {
    localStorage.removeItem(KEY);
}
