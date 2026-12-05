export function DashboardIllustration() {
  return (
    <svg width="320" height="320" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="100" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />
      <g>
        <rect x="56" y="140" width="18" height="30" rx="3" fill="var(--accent)" opacity="0.5" />
        <rect x="80" y="120" width="18" height="50" rx="3" fill="var(--accent)" opacity="0.7" />
        <rect x="104" y="95" width="18" height="75" rx="3" fill="var(--accent2)" opacity="0.9" />
        <rect x="128" y="68" width="18" height="102" rx="3" fill="var(--accent2)" />
      </g>
      <path d="M 128 68 L 146 68 L 137 46 Z" fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" opacity="0.8" />
      <circle cx="54" cy="55" r="2" fill="var(--accent3)" opacity="0.7" />
      <circle cx="175" cy="150" r="2" fill="var(--accent2)" opacity="0.6" />
      <circle cx="165" cy="60" r="1.6" fill="var(--accent)" opacity="0.5" />
    </svg>
  );
}
