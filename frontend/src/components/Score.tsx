// Small visuals for "how well do you know this": a bar, a ring, and the colour scale they share.
// Every value here is a fraction from 0 to 1 (mastery, or an exam score divided by 10).

// Shared with pages that colour a single number; it only costs fast-refresh for this file.
// eslint-disable-next-line react-refresh/only-export-components
export function scoreColor(value: number) {
  if (value >= 0.7) return '#34d399'; // emerald-400: solid
  if (value >= 0.4) return '#fbbf24'; // amber-400: getting there
  return '#fb7185'; // rose-400: weak
}

export function MasteryBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2" title={`Mastery ${pct}%`}>
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-white/10">
        <div
          className="h-full rounded-full transition-[width] duration-700"
          style={{ width: `${pct}%`, background: scoreColor(value), boxShadow: `0 0 8px ${scoreColor(value)}66` }}
        />
      </div>
      <span className="w-8 text-xs tabular-nums text-stone-400">{pct}%</span>
    </div>
  );
}

// A circular gauge. `label` defaults to the percentage.
export function ScoreRing({ value, label, size = 48 }: { value: number; label?: string; size?: number }) {
  const r = 16;
  const circumference = 2 * Math.PI * r;
  const color = scoreColor(value);
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox="0 0 40 40" className="size-full -rotate-90">
        <circle cx="20" cy="20" r={r} fill="none" strokeWidth="3.5" stroke="rgb(255 255 255 / 0.08)" />
        <circle
          cx="20" cy="20" r={r} fill="none" strokeWidth="3.5" strokeLinecap="round" stroke={color}
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - Math.max(0.001, value))}
          className="transition-[stroke-dashoffset] duration-1000 ease-out"
        />
      </svg>
      <span
        className="absolute inset-0 grid place-items-center font-semibold tabular-nums text-stone-100"
        style={{ fontSize: size * 0.27 }}
      >
        {label ?? Math.round(value * 100)}
      </span>
    </div>
  );
}
