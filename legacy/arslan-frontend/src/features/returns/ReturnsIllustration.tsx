export function ReturnsIllustration() {
  return (
    <svg width="220" height="220" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      <path className="undo-arrow" d="M100 60 A 50 50 0 1 0 140 150" fill="none" stroke="var(--accent)" strokeWidth="3" strokeLinecap="round" />
      <path className="undo-arrowhead" d="M120 140 L140 150 L146 128" fill="none" stroke="var(--accent)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />

      <rect className="return-box" x="78" y="86" width="44" height="44" rx="6" fill="var(--accent2)" opacity="0.85" />
      <line className="return-box-strap" x1="78" y1="108" x2="122" y2="108" stroke="var(--surface-0)" strokeWidth="2" opacity="0.4" />

      <circle className="sparkle-a" cx="50" cy="70" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="170" cy="60" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="162" cy="168" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
