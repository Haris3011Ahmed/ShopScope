import { useEffect } from "react";

interface WelcomeBurstProps { name: string; onDone: () => void; duration?: number; }

/** ID-card-slide motif for a new staff account — a sheen sweeps across a
 *  card bearing their initial, distinct from every transactional burst
 *  elsewhere in the app, because onboarding a person isn't a transaction. */
export function WelcomeBurst({ name, onDone, duration = 1100 }: WelcomeBurstProps) {
  useEffect(() => {
    const t = setTimeout(onDone, duration);
    return () => clearTimeout(t);
  }, [onDone, duration]);

  return (
    <div className="success-burst-overlay">
      <div className="welcome-card">
        <div className="welcome-card-sheen" />
        <div className="welcome-card-avatar"><span>{name.charAt(0).toUpperCase()}</span></div>
        <div className="welcome-card-text">
          <span className="welcome-card-label">Welcome aboard</span>
          <span className="welcome-card-name">{name}</span>
        </div>
      </div>
    </div>
  );
}
