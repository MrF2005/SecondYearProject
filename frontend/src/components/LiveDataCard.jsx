import { memo } from 'react';

export default memo(function LiveDataCard({ icon, title, subtitle, iconClass, children, onExpand, expanded }) {
    return (
        <div className={`data-card ${expanded ? 'expanded' : ''}`}>
            <div
                className="data-card-header"
                role="button"
                tabIndex={0}
                aria-label={expanded ? 'Collapse section' : 'Expand section'}
                aria-expanded={expanded}
                onClick={onExpand}
                onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onExpand?.();
                    }
                }}
            >
                <div className={`data-icon ${iconClass}`}>{icon}</div>
                <div className="data-card-title">
                    <h3>{title}</h3>
                    <p>{subtitle}</p>
                </div>
                <span className="expand-icon" aria-hidden="true">{'\u2304'}</span>
            </div>
            {expanded && children}
        </div>
    );
});
