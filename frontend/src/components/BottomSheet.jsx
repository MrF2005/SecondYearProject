import { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

export default function BottomSheet({ title, onClose, children }) {
    const sheetRef = useRef(null);

    // Keyboard close
    useEffect(() => {
        const handleEscape = (e) => { if (e.key === 'Escape') onClose(); };
        document.addEventListener('keydown', handleEscape);
        return () => document.removeEventListener('keydown', handleEscape);
    }, [onClose]);

    // Swipe down to dismiss (mobile)
    useEffect(() => {
        const el = sheetRef.current;
        if (!el) return;
        let startY = 0;

        function onTouchStart(e) {
            startY = e.touches[0].clientY;
            el.style.transition = 'none';
        }
        function onTouchMove(e) {
            const dy = e.touches[0].clientY - startY;
            if (dy > 0) el.style.transform = `translateY(${dy}px)`;
        }
        function onTouchEnd(e) {
            const dy = e.changedTouches[0].clientY - startY;
            el.style.transition = '';
            el.style.transform = '';
            if (dy > 80) onClose();
        }

        el.addEventListener('touchstart', onTouchStart, { passive: true });
        el.addEventListener('touchmove', onTouchMove, { passive: true });
        el.addEventListener('touchend', onTouchEnd, { passive: true });
        return () => {
            el.removeEventListener('touchstart', onTouchStart);
            el.removeEventListener('touchmove', onTouchMove);
            el.removeEventListener('touchend', onTouchEnd);
        };
    }, [onClose]);

    return createPortal(
        <div className="modal-overlay" onClick={onClose}>
            <div
                ref={sheetRef}
                className="bottom-sheet"
                role="dialog"
                aria-modal="true"
                aria-label={title}
                onClick={(e) => e.stopPropagation()}
            >
                <div className="bottom-sheet-handle" aria-hidden="true" />
                <div className="modal-header">
                    <h2 className="modal-title">{title}</h2>
                    <button className="modal-close" onClick={onClose}>&times;</button>
                </div>
                {children}
            </div>
        </div>,
        document.body
    );
}
