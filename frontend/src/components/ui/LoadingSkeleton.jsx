// Gray placeholder blocks shown while data loads. The visible blocks
// are hidden from screen readers; `label` is announced instead.
export function SkeletonBlock({ width = "100%", height = 16, radius, className = "" }) {
  return (
    <span
      className={`skeleton ${className}`.trim()}
      style={{ width, height, borderRadius: radius }}
      aria-hidden="true"
    />
  );
}

function LoadingSkeleton({ label = "Loading...", lines = 3, className = "" }) {
  return (
    <div className={`skeleton-group ${className}`.trim()} role="status" aria-busy="true">
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, index) => (
        <SkeletonBlock key={index} width={index === lines - 1 ? "60%" : "100%"} />
      ))}
    </div>
  );
}

export default LoadingSkeleton;
