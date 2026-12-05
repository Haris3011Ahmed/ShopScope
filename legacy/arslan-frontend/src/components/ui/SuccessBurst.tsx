import { useEffect } from "react";

interface SuccessBurstProps {
  message: string;
  onDone: () => void;
  duration?: number;
}

/** Full-screen celebratory moment for the single highest-stakes action in
 *  the app (POS checkout). Deliberately NOT reused everywhere else — one
 *  focal point, not uniform decoration. */
export function SuccessBurst({ message, onDone, duration = 950 }: SuccessBurstProps) {
  useEffect(() => {
    const t = setTimeout(onDone, duration);
    return () => clearTimeout(t);
  }, [onDone, duration]);

  return (
    <div className="success-burst-overlay">
      <div className="success-burst-core">
        <svg viewBox="0 0 80 80" width="80" height="80">
          <circle cx="40" cy="40" r="36" fill="none" stroke="var(--accent)" strokeWidth="2" className="burst-ring" />
          <path d="M24 42 L35 53 L57 29" fill="none" stroke="var(--accent)" strokeWidth="4"
                strokeLinecap="round" strokeLinejoin="round" className="burst-check" />
        </svg>
        <p className="success-burst-text">{message}</p>
      </div>
      {Array.from({ length: 8 }).map((_, i) => (
        <span
          key={i}
          className="burst-spark"
          style={{ "--angle": `${i * 45}deg` } as React.CSSProperties}
        />
      ))}
    </div>
  );
}
