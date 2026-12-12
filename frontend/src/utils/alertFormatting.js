// AI-assisted: Claude Sonnet 4.6, 2026-04-21
// Shared severity-to-colour / icon helpers used by the Alerts dashboard page
// and the Home view's alerts card. Extracted to avoid duplicating the same
// mapping in two components.

export function severityColor(severity) {
    switch (severity) {
        case 'high': return '#ef4444';
        case 'medium': return '#f59e0b';
        default: return '#3b82f6';
    }
}

export function severityIcon(severity) {
    switch (severity) {
        case 'high': return '\u26D4';      // ⛔
        case 'medium': return '\u26A0\uFE0F'; // ⚠️
        default: return '\u2139\uFE0F';    // ℹ️
    }
}
