import { useEffect } from "react";
import { PackageCheck } from "lucide-react";

interface StampBurstProps {
  message: string;
  onDone: () => void;
  duration?: number;
}

/** Seal/stamp-style confirmation, distinct from SuccessBurst (checkout)
 *  so the two highest-stakes moments feel different, not reused drama. */
export function StampBurst({ message, onDone, duration = 1050 }: StampBurstProps) {
  useEffect(() => {
    const t = setTimeout(onDone, duration);
    return () => clearTimeout(t);
  }, [onDone, duration]);

  return (
    <div className="success-burst-overlay">
      <div className="stamp-core">
        <div className="stamp-seal">
          <PackageCheck size={30} />
        </div>
        <p className="stamp-text">{message}</p>
      </div>
      {Array.from({ length: 10 }).map((_, i) => (
        <span key={i} className="burst-spark" style={{ "--angle": `${i * 36}deg` } as React.CSSProperties} />
      ))}
    </div>
  );
}
