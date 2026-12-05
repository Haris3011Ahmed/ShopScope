interface StatItem { label: string; value: string; }

export function StatStrip({ items }: { items: StatItem[] }) {
  return (
    <div className="stat-strip">
      {items.map((it, i) => (
        <div key={it.label} className="stat-strip-item" style={{ animationDelay: `${i * 0.08}s` }}>
          <span className="stat-strip-label">{it.label}</span>
          <span className="stat-strip-value tabular">{it.value}</span>
        </div>
      ))}
    </div>
  );
}
