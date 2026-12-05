export function ExpenseIllustration() {
  return (
    <svg width="300" height="300" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      <path className="hourglass-top" d="M70 58 L150 58 L110 108 Z" fill="var(--accent)" opacity="0.5" />
      <path className="hourglass-bottom" d="M70 160 L150 160 L110 108 Z" fill="var(--accent2)" opacity="0.85" />
      <rect className="hourglass-frame" x="64" y="52" width="92" height="6" rx="3" fill="var(--accent3)" />
      <rect className="hourglass-frame" x="64" y="160" width="92" height="6" rx="3" fill="var(--accent3)" />

      <circle className="drip drip-1" cx="110" cy="106" r="3" fill="var(--accent)" />
      <circle className="drip drip-2" cx="110" cy="106" r="3" fill="var(--accent)" />
      <circle className="drip drip-3" cx="110" cy="106" r="3" fill="var(--accent)" />

      <circle className="sparkle-a" cx="44" cy="80" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="180" cy="140" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="54" cy="150" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
