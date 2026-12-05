export function ProjectionsIllustration() {
  return (
    <svg width="220" height="220" viewBox="0 0 220 220" fill="none">
      <circle className="orbit-ring" cx="110" cy="110" r="92" stroke="var(--accent)" strokeWidth="1" strokeDasharray="2 9" opacity="0.3" />

      {/* connective lines, drawn in first */}
      <path className="neural-line nl-1" d="M70 150 L110 110" stroke="var(--accent)" strokeWidth="1.5" />
      <path className="neural-line nl-2" d="M150 150 L110 110" stroke="var(--accent2)" strokeWidth="1.5" />
      <path className="neural-line nl-3" d="M70 70 L110 110" stroke="var(--accent3)" strokeWidth="1.5" />
      <path className="neural-line nl-4" d="M150 70 L110 110" stroke="var(--accent)" strokeWidth="1.5" />
      <path className="neural-line nl-5" d="M70 150 L70 70" stroke="var(--accent2)" strokeWidth="1" opacity="0.5" />
      <path className="neural-line nl-6" d="M150 150 L150 70" stroke="var(--accent3)" strokeWidth="1" opacity="0.5" />

      {/* traveling pulses along two of the lines */}
      <circle className="neural-pulse np-1" r="3" fill="var(--accent)" />
      <circle className="neural-pulse np-2" r="3" fill="var(--accent2)" />

      {/* nodes */}
      <circle className="neural-node nn-center" cx="110" cy="110" r="11" fill="var(--accent)" />
      <circle className="neural-node nn-a" cx="70" cy="150" r="7" fill="var(--accent3)" />
      <circle className="neural-node nn-b" cx="150" cy="150" r="7" fill="var(--accent2)" />
      <circle className="neural-node nn-c" cx="70" cy="70" r="7" fill="var(--accent2)" />
      <circle className="neural-node nn-d" cx="150" cy="70" r="7" fill="var(--accent3)" />

      <circle className="sparkle-a" cx="42" cy="110" r="2" fill="var(--accent3)" />
      <circle className="sparkle-b" cx="178" cy="110" r="1.8" fill="var(--accent2)" />
      <circle className="sparkle-c" cx="110" cy="40" r="1.6" fill="var(--accent)" />
    </svg>
  );
}
