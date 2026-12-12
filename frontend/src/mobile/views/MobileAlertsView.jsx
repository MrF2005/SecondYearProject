import { useState } from 'react';
import { useAlerts } from '../../hooks/useAlerts';

const FILTERS = [
    { key: 'all',  label: 'All' },
    { key: 'rail', label: '\uD83D\uDE82 Rail' },
    { key: 'road', label: '\uD83D\uDE97 Road' },
];

function severityIcon(severity) {
    switch (severity) {
        case 'high':   return '\u26D4';
        case 'medium': return '\u26A0\uFE0F';
        default:       return '\u2139\uFE0F';
    }
}

export default function MobileAlertsView() {
    const [filter, setFilter] = useState('all');
    const [autoRefresh, setAutoRefresh] = useState(true);
    const { alerts, isLoading, lastUpdated, refresh } = useAlerts({ autoRefresh });

    const filtered = filter === 'all' ? alerts : alerts.filter(a => a.type === filter);

    const formatUpdated = () => {
        if (!lastUpdated) return '';
        const diff = Math.floor((Date.now() - lastUpdated) / 60000);
        return diff === 0 ? 'just now' : `${diff} min ago`;
    };

    return (
        <div className="m-alerts">
            <div className="m-filter-scroll">
                {FILTERS.map(f => (
                    <button
                        key={f.key}
                        className={`m-filter-chip${filter === f.key ? ' active' : ''}`}
                        onClick={() => setFilter(f.key)}
                    >
                        {f.label}
                    </button>
                ))}
                <button
                    className={`m-filter-chip${autoRefresh ? ' active' : ''}`}
                    onClick={() => setAutoRefresh(!autoRefresh)}
                    aria-label="Toggle auto-refresh"
                >
                    {autoRefresh ? '\u23F8 Auto' : '\u25B6 Auto'}
                </button>
                <button
                    className="m-filter-chip"
                    onClick={refresh}
                    aria-label="Refresh alerts"
                >
                    &#x21BB; Refresh
                </button>
            </div>

            {lastUpdated && (
                <p className="m-alerts-updated">Updated {formatUpdated()}</p>
            )}

            {isLoading ? (
                <div className="m-spinner">&#x23F3; Checking for alerts…</div>
            ) : filtered.length === 0 ? (
                <div className="m-alerts-empty">
                    <span style={{ fontSize: '2rem', display: 'block', marginBottom: '0.5rem' }}>&#x2705;</span>
                    <div className="m-alerts-empty-title">No active alerts</div>
                    <div className="m-alerts-empty-sub">All services are running normally.</div>
                </div>
            ) : (
                <div className="m-alerts-list" aria-live="polite" aria-atomic="false">
                    <p className="m-alerts-count">
                        {filtered.length} alert{filtered.length !== 1 ? 's' : ''} active
                    </p>
                    {filtered.map(alert => (
                        <div key={alert.id} className={`m-alert-card sev-${alert.severity}`}>
                            <div className="m-alert-head">
                                <div className="m-alert-title">
                                    {severityIcon(alert.severity)} {alert.title}
                                </div>
                                <span className={`m-alert-badge sev-${alert.severity}`}>
                                    {(alert.severity ?? '').toUpperCase()}
                                </span>
                            </div>
                            <p className="m-alert-desc">{alert.description}</p>
                            <div className="m-alert-meta">
                                <span>{alert.source}</span>
                                <span>{alert.type}</span>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
