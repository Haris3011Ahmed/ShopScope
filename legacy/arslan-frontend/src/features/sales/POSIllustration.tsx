export function POSIllustration() {
  return (
    <svg width="220" height="220" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      <line className="cart-handle" x1="60" y1="90" x2="40" y2="58" stroke="var(--accent3)" strokeWidth="3" strokeLinecap="round" />
      <path className="cart-body" d="M60 90 L168 90 L156 152 L78 152 Z" fill="var(--accent)" opacity="0.55" />
      <circle className="cart-wheel cart-wheel-a" cx="92" cy="170" r="8" fill="var(--accent2)" />
      <circle className="cart-wheel cart-wheel-b" cx="146" cy="170" r="8" fill="var(--accent2)" />

      <rect className="item-chip item-chip-1" x="92" y="104" width="18" height="18" rx="3" fill="var(--accent3)" />
      <rect className="item-chip item-chip-2" x="118" y="110" width="18" height="18" rx="3" fill="var(--accent2)" />
      <rect className="item-chip item-chip-3" x="78" y="126" width="18" height="18" rx="3" fill="var(--accent)" />

      <rect className="scan-beam" x="40" y="48" width="140" height="3" rx="1.5" fill="var(--accent)" opacity="0.7" />

      <circle className="sparkle-a" cx="42" cy="130" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="182" cy="70" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="174" cy="160" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
