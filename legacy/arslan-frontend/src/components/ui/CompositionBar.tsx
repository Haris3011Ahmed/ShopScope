interface Segment { label: string; value: number; color: string; }

/** Generic segmented composition bar — category breakdown on Expenses,
 *  role breakdown on Staff. Reuses the same gaugeFill keyframe already
 *  defined for StockGauge, so segments fill in on mount. */
export function CompositionBar({ segments }: { segments: Segment[] }) {
  const total = segments.reduce((s, x) => s + x.value, 0) || 1;
  return (
    <div className="comp-bar-wrap">
      <div className="comp-bar-track">
        {segments.map((s, i) => (
          <div
            key={s.label}
            className="comp-bar-segment"
            style={{ ["--fill" as any]: `${(s.value / total) * 100}%`, background: s.color, animationDelay: `${0.1 + i * 0.08}s` }}
          />
        ))}
      </div>
      <div className="comp-bar-legend">
        {segments.map((s) => (
          <span key={s.label}><i className="comp-dot" style={{ background: s.color }} /> {s.label} <b className="tabular">{s.value}</b></span>
        ))}
      </div>
    </div>
  );
}
