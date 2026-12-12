export const TRANSPORT_ICONS = { bus: '\uD83D\uDE8C', train: '\uD83D\uDE82', mixed: '\uD83D\uDE8C\uD83D\uDE82' };
export const transportIcon = (type) => TRANSPORT_ICONS[type] ?? '\uD83D\uDE8C';

export const FILTER_ICONS = { bus: '\uD83D\uDE8C', train: '\uD83D\uDE82', accessibility: '\u267F' };
export const filterIcon = (f) => FILTER_ICONS[f] ?? '';

export const transferText = (n) =>
    n === 0 ? 'Direct' : `${n} change${n > 1 ? 's' : ''}`;

export const badgeLabel = (badge) =>
    badge === 'recommended' ? 'Recommended' : 'Fastest';
