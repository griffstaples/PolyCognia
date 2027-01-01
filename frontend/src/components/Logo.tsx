// The Polycognia mark: one bright idea linked to many others ("poly" = many, "cognia" = knowing).
// Same drawing as public/favicon.svg.
const nodes = [[8.5, 12.5], [15.5, 7.5], [23.5, 11.5], [22, 22.5], [11, 22]];

export default function Logo({ className = 'size-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#1c1917" stroke="rgb(255 255 255 / 0.08)" />
      <g fill="none" stroke="#fbbf24" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        {/* The outer ring of ideas, then the spokes joining each one to the centre. */}
        <path d="M8.5 12.5L15.5 7.5L23.5 11.5L22 22.5L11 22" strokeOpacity=".5" />
        <path d={nodes.map(([x, y]) => `M16 16L${x} ${y}`).join('')} strokeOpacity=".75" />
      </g>
      {nodes.map(([x, y]) => <circle key={`${x},${y}`} cx={x} cy={y} r="1.9" fill="#fbbf24" />)}
      <circle cx="16" cy="16" r="3.1" fill="#fde68a" />
    </svg>
  );
}
