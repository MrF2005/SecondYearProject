export default function SkeletonCard({ lines = 3 }) {
    return (
        <div className="skeleton-card" aria-hidden="true">
            <div className="skeleton-line skeleton-line--wide" />
            {Array.from({ length: lines - 1 }).map((_, i) => (
                <div key={i} className={`skeleton-line${i === lines - 2 ? ' skeleton-line--narrow' : ''}`} />
            ))}
        </div>
    );
}
