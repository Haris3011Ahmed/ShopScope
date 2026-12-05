import { useState } from "react";
import { Check } from "lucide-react";
import type { ActionItem } from "./api";

export function ActionChecklist({ actions }: { actions: ActionItem[] }) {
  const [checked, setChecked] = useState<Set<number>>(new Set());

  function toggle(i: number) {
    setChecked((prev) => {
      const next = new Set(prev);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });
  }

  if (!actions.length) return <p className="muted" style={{ fontSize: 13 }}>No specific actions suggested for this topic right now.</p>;

  return (
    <div className="action-checklist">
      {actions.map((a, i) => {
        const isChecked = checked.has(i);
        const pct = Math.round(a.confidence_score * 100);
        return (
          <div key={i} className={`action-item ${isChecked ? "done" : ""}`} style={{ animationDelay: `${i * 0.07}s` }}>
            <button className="action-check" onClick={() => toggle(i)} aria-label="Mark done">
              {isChecked && <Check size={13} />}
            </button>
            <div className="action-item-body">
              <div className="action-item-title">{a.action}</div>
              <div className="action-item-rationale">{a.rationale}</div>
              <div className="action-item-meta">
                <div className="confidence-meter">
                  <div className="confidence-meter-track">
                    <div className="confidence-meter-fill" style={{ ["--fill" as any]: `${pct}%` }} />
                  </div>
                  <span className="confidence-meter-label tabular">{pct}% confidence</span>
                </div>
                <span className="impact-chip">{a.estimated_impact}</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
