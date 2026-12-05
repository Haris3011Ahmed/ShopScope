import { useEffect } from "react";

interface InkStampBurstProps { message: string; onDone: () => void; duration?: number; }

/** Rubber-stamp motif for expense logging — rectangular, red ink, ink
 *  droplets scattering — visually distinct from the circular seal used
 *  on Purchases and the checkmark used on POS checkout. */
export function InkStampBurst({ message, onDone, duration = 1000 }: InkStampBurstProps) {
  useEffect(() => {
    const t = setTimeout(onDone, duration);
    return () => clearTimeout(t);
  }, [onDone, duration]);

  return (
    <div className="success-burst-overlay">
      <div className="ink-stamp-rect">{message}</div>
      {Array.from({ length: 12 }).map((_, i) => (
        <span key={i} className="ink-splat" style={{ "--angle": `${i * 30}deg`, "--dist": `${40 + (i % 3) * 16}px` } as React.CSSProperties} />
      ))}
    </div>
  );
}
