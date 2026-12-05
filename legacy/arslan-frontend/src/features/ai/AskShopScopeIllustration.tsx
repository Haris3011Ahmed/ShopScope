export function AskShopScopeIllustration() {
  return (
    <svg width="220" height="220" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      <circle className="radar-ring rr-1" cx="110" cy="110" r="30" stroke="var(--accent)" strokeWidth="1.5" fill="none" />
      <circle className="radar-ring rr-2" cx="110" cy="110" r="52" stroke="var(--accent2)" strokeWidth="1" fill="none" />
      <circle className="radar-ring rr-3" cx="110" cy="110" r="74" stroke="var(--accent3)" strokeWidth="1" fill="none" />

      <g className="radar-sweep-wrap">
        <path className="radar-sweep" d="M110 110 L110 36 A74 74 0 0 1 162 62 Z" fill="var(--accent)" opacity="0.18" />
        <line x1="110" y1="110" x2="110" y2="36" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" opacity="0.8" />
      </g>

      <circle cx="110" cy="110" r="5" fill="var(--accent)" />

      <circle className="radar-blip rb-1" cx="138" cy="86" r="4" fill="var(--accent2)" />
      <circle className="radar-blip rb-2" cx="80" cy="134" r="4" fill="var(--accent3)" />
      <circle className="radar-blip rb-3" cx="150" cy="140" r="4" fill="var(--accent)" />

      <circle className="sparkle-a" cx="40" cy="60" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="182" cy="150" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="50" cy="170" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
