export function TeamIllustration() {
  return (
    <svg width="300" height="300" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      <path className="org-line org-line-1" d="M110 70 C 90 95, 70 105, 56 130" fill="none" stroke="var(--accent)" strokeWidth="2" />
      <path className="org-line org-line-2" d="M110 70 C 130 95, 150 105, 164 130" fill="none" stroke="var(--accent2)" strokeWidth="2" />

      <g className="org-node org-node-owner">
        <circle cx="110" cy="62" r="18" fill="var(--accent)" opacity="0.9" />
        <circle cx="110" cy="62" r="4" fill="var(--surface-0)" />
      </g>
      <g className="org-node org-node-a">
        <circle cx="52" cy="140" r="14" fill="var(--accent3)" opacity="0.85" />
        <circle className="org-pulse" cx="52" cy="140" r="4" fill="var(--success)" />
      </g>
      <g className="org-node org-node-b">
        <circle cx="168" cy="140" r="14" fill="var(--accent2)" opacity="0.85" />
        <circle className="org-pulse" cx="168" cy="140" r="4" fill="var(--success)" />
      </g>

      <circle className="sparkle-a" cx="40" cy="60" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="180" cy="55" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="188" cy="175" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
