export function RestockIllustration() {
  return (
    <svg width="300" height="300" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      {/* conveyor line */}
      <line x1="30" y1="178" x2="190" y2="178" stroke="var(--text-muted)" strokeWidth="2" opacity="0.25" />
      <circle cx="40" cy="178" r="5" fill="none" stroke="var(--accent)" strokeWidth="1.5" opacity="0.5" />
      <circle cx="180" cy="178" r="5" fill="none" stroke="var(--accent)" strokeWidth="1.5" opacity="0.5" />

      {/* crates stacking in, staggered */}
      <g>
        <rect className="crate crate-1" x="54" y="140" width="34" height="34" rx="4" fill="var(--accent)" opacity="0.55" />
        <rect className="crate crate-2" x="93" y="118" width="34" height="56" rx="4" fill="var(--accent2)" opacity="0.8" />
        <rect className="crate crate-3" x="132" y="90" width="34" height="84" rx="4" fill="var(--accent3)" opacity="0.95" />
        <line className="crate-strap crate-strap-1" x1="54" y1="157" x2="88" y2="157" stroke="var(--surface-0)" strokeWidth="2" opacity="0.4" />
        <line className="crate-strap crate-strap-2" x1="93" y1="146" x2="127" y2="146" stroke="var(--surface-0)" strokeWidth="2" opacity="0.4" />
        <line className="crate-strap crate-strap-3" x1="132" y1="132" x2="166" y2="132" stroke="var(--surface-0)" strokeWidth="2" opacity="0.4" />
      </g>

      {/* up-arrow motif above tallest crate */}
      <path className="restock-arrow" d="M149 70 L149 46 M138 58 L149 46 L160 58"
            fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />

      <circle className="sparkle-a" cx="46" cy="70" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="186" cy="60" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="30" cy="130" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
