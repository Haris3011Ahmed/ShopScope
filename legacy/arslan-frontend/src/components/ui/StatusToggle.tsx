interface StatusToggleProps {
  active: boolean;
  onToggle: () => void;
  pending?: boolean;
}

/** Animated sliding switch, replacing a plain activate/deactivate button —
 *  the toggle motion itself is the feedback, so this is deliberately the
 *  ONLY animation on this interaction (no full-screen burst for something
 *  this routine). */
export function StatusToggle({ active, onToggle, pending }: StatusToggleProps) {
  return (
    <button className={`status-toggle ${active ? "on" : "off"}`} onClick={onToggle} disabled={pending} aria-label={active ? "Deactivate" : "Activate"}>
      <span className="status-toggle-knob" />
      <span className="status-toggle-label">{active ? "Active" : "Inactive"}</span>
    </button>
  );
}
