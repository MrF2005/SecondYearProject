const tabs = [
    { id: 'home',       icon: '\uD83C\uDFE0', label: 'Home' },
    { id: 'plan',       icon: '\uD83D\uddfa\uFE0F', label: 'Plan' },
    { id: 'live-map',   icon: '\uD83D\uDCCD', label: 'Live Map' },
    { id: 'departures', icon: '\uD83D\uDE8C', label: 'Departs' },
    { id: 'alerts',     icon: '\uD83D\uDD14', label: 'Alerts' },
];

export default function BottomTabBar({ currentPage, onNavigate }) {
    return (
        <nav className="bottom-tab-bar" aria-label="Main navigation">
            {tabs.map(tab => (
                <button
                    key={tab.id}
                    className={`bottom-tab${currentPage === tab.id ? ' bottom-tab--active' : ''}`}
                    onClick={() => onNavigate(tab.id)}
                    aria-label={tab.label}
                    aria-current={currentPage === tab.id ? 'page' : undefined}
                >
                    <span className="bottom-tab-icon" aria-hidden="true">{tab.icon}</span>
                    <span className="bottom-tab-label">{tab.label}</span>
                </button>
            ))}
        </nav>
    );
}
