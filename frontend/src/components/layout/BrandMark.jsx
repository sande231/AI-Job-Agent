// The AI Job Agent mark: a rising path through three steps (search,
// apply, offer) ending in a spark for the AI assistant.
function BrandMark({ size = 32, className = "" }) {
  return (
    <svg
      className={`brand-mark ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      focusable="false"
    >
      <rect width="32" height="32" rx="9" fill="#2563EB" />
      <path
        d="M8 21.5 13.5 16l4 3.5L23.5 12"
        stroke="#FFFFFF"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="8" cy="21.5" r="2" fill="#FFFFFF" />
      <path
        d="M24 6.5l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9z"
        fill="#C4B5FD"
      />
    </svg>
  );
}

export default BrandMark;
