import { useEffect } from 'react';

export default function Notification({ message, type, onClose }) {
    useEffect(() => {
        const timer = setTimeout(onClose, 3000);
        return () => clearTimeout(timer);
    }, [onClose]);

    return (
        <div className={`notification ${type}`} role="alert" aria-live="polite" aria-atomic="true">
            <span>{type === 'success' ? '\u2713' : type === 'error' ? '\u2717' : '\u2139'}</span>
            <span>{message}</span>
        </div>
    );
}
