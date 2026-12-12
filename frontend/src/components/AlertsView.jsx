import { useState } from 'react';
import { useAlerts } from '../hooks/useAlerts';
import { severityColor, severityIcon } from '../utils/alertFormatting';

export default function AlertsView() {
    const [filter, setFilter] = useState('all'); // 'all', 'rail', 'road'
    const [autoRefresh, setAutoRefresh] = useState(true);
    const { alerts, isLoading, lastUpdated, refresh: fetchAlerts } = useAlerts({ autoRefresh });

    const filtered = filter === 'all' ? alerts : alerts.filter(a => a.type === filter);

    const formatUpdated = () => {
        if (!lastUpdated) return '';
        const diff = Math.floor((Date.now() - lastUpdated) / 60000);
        return diff === 0 ? 'just now' : `${diff} min ago`;
    };

    return (
        <div className="content-page">
            <div style={{ marginBottom: '1.5rem' }}>
                <h2 style={{ fontSize: '1.5rem', fontWeight: 600, color: '#1e293b' }}>
                    {'\u26A0\uFE0F'} Travel Alerts
                </h2>
                <p style={{ color: '#64748b', marginTop: '0.25rem', fontSize: '0.9rem' }}>
                    Live disruptions and service updates
                </p>
            </div>

            {/* Filter bar */}
            <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
                {[
                    { key: 'all', label: 'All' },
                    { key: 'rail', label: '\uD83D\uDE82 Rail' },
                    { key: 'road', label: '\uD83D\uDE97 Road' },
                ].map(f => (
                    <button
                        key={f.key}
                        onClick={() => setFilter(f.key)}
                        className={`filter-chip ${filter === f.key ? 'active' : ''}`}
                    >
                        {f.label}
                    </button>
                ))}

                <div style={{ marginLeft: 'auto', display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    <button
                        onClick={() => setAutoRefresh(!autoRefresh)}
                        style={{
                            padding: '0.4rem 0.75rem',
                            borderRadius: '0.375rem',
                            border: 'none',
                            backgroundColor: autoRefresh ? '#10b981' : '#e2e8f0',
                            color: autoRefresh ? '#fff' : '#1e293b',
                            cursor: 'pointer',
                            fontWeight: 500,
                            fontSize: '0.8rem',
                        }}
                    >
                        {autoRefresh ? '\u23F8 Auto' : '\u25B6 Auto'}
                    </button>
                    <button className="refresh-btn" onClick={fetchAlerts}>
                        <span className="refresh-icon">{'\u21BB'}</span> Refresh
                    </button>
                </div>
            </div>

            {lastUpdated && (
                <p style={{ fontSize: '0.75rem', color: '#94a3b8', marginBottom: '1rem' }}>
                    Updated {formatUpdated()}
                </p>
            )}

            {/* Alerts list */}
            {isLoading ? (
                <div style={{ padding: '3rem', textAlign: 'center', color: '#94a3b8' }}>
                    <div style={{ fontSize: '2rem', marginBottom: '0.75rem' }}>{'\u23F3'}</div>
                    <p>Checking for travel alerts...</p>
                </div>
            ) : filtered.length === 0 ? (
                <div style={{
                    padding: '3rem',
                    textAlign: 'center',
                    backgroundColor: '#f0fdf4',
                    borderRadius: '0.75rem',
                    border: '1px solid #bbf7d0',
                }}>
                    <div style={{ fontSize: '2.5rem', marginBottom: '0.75rem' }}>{'\u2705'}</div>
                    <p style={{ fontWeight: 600, color: '#166534', marginBottom: '0.25rem' }}>
                        No active alerts
                    </p>
                    <p style={{ color: '#64748b', fontSize: '0.85rem' }}>
                        All services are running normally across the network.
                    </p>
                </div>
            ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <p style={{ fontSize: '0.85rem', color: '#64748b', fontWeight: 500 }}>
                        {filtered.length} alert{filtered.length !== 1 ? 's' : ''} active
                    </p>
                    {filtered.map(alert => (
                        <div
                            key={alert.id}
                            style={{
                                borderLeft: `4px solid ${severityColor(alert.severity)}`,
                                padding: '1rem',
                                backgroundColor: '#f8fafc',
                                borderRadius: '0.375rem',
                            }}
                        >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
                                <div style={{ flex: 1 }}>
                                    <div style={{ fontWeight: 600, color: '#1e293b', marginBottom: '0.25rem' }}>
                                        {severityIcon(alert.severity)} {alert.title}
                                    </div>
                                    <p style={{ color: '#475569', fontSize: '0.875rem', margin: 0 }}>
                                        {alert.description}
                                    </p>
                                </div>
                                <span style={{
                                    padding: '0.2rem 0.5rem',
                                    borderRadius: '0.25rem',
                                    fontSize: '0.7rem',
                                    fontWeight: 600,
                                    backgroundColor: severityColor(alert.severity),
                                    color: '#fff',
                                    whiteSpace: 'nowrap',
                                }}>
                                    {(alert.severity ?? '').toUpperCase()}
                                </span>
                            </div>
                            <div style={{ display: 'flex', gap: '1rem', marginTop: '0.5rem', fontSize: '0.75rem', color: '#94a3b8' }}>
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
