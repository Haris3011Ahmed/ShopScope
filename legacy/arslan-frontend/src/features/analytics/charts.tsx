import { EmptyState } from "@/components/ui/EmptyState";
import type { ChartPoint } from "./api";

export function CategoryBarChart({ data }: { data: ChartPoint[] }) {
  if (!data.length) return <EmptyState title="No category revenue yet" desc="Complete a few sales to see this chart fill in." />;

  const width = 420, height = 260, baseline = 230, top = 20;
  const max = Math.max(...data.map((d) => d.value), 1);
  const slot = (width - 80) / data.length;
  const barWidth = Math.min(64, slot - 20);

  return (
    <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`}>
      <line x1={30} y1={baseline} x2={width - 20} y2={baseline} stroke="var(--text-muted)" strokeWidth="1" opacity="0.3" />
      {data.map((d, i) => {
        const barHeight = ((d.value / max) * (baseline - top));
        const x = 50 + i * slot;
        return (
          <g key={d.label}>
            <rect className="bar-rect" style={{ animationDelay: `${0.15 + i * 0.1}s` }} x={x} y={baseline - barHeight} width={barWidth} height={barHeight} rx="3" />
            <text className="chart-axis-label" x={x + barWidth / 2} y={248} textAnchor="middle">{d.label.toUpperCase()}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function RevenueTrendChart({ data }: { data: ChartPoint[] }) {
  if (!data.length) return <EmptyState title="No sales yet" desc="This chart fills in once checkouts start coming through." />;

  const width = 420, height = 260, baseline = 230, top = 24;
  const max = Math.max(...data.map((d) => d.value), 1);
  const stepX = data.length > 1 ? (width - 60) / (data.length - 1) : 0;

  const points = data.map((d, i) => {
    const x = 30 + i * stepX;
    const y = baseline - (d.value / max) * (baseline - top);
    return { x, y, label: d.label };
  });

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`).join(" ");
  const areaPath = `${linePath} L ${points[points.length - 1].x} ${baseline} L ${points[0].x} ${baseline} Z`;

  return (
    <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`}>
      <defs>
        <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.3" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
      </defs>
      <line x1={30} y1={baseline} x2={width - 20} y2={baseline} stroke="var(--text-muted)" strokeWidth="1" opacity="0.3" />
      <path className="trend-area" d={areaPath} fill="url(#trendFill)" />
      <path className="trend-path" d={linePath} />
      {points.map((p, i) => (
        <circle key={i} className="trend-point" style={{ animationDelay: `${0.4 + i * 0.25}s` }} cx={p.x} cy={p.y} r="4" />
      ))}
      {points.map((p, i) => (
        <text key={i} className="chart-axis-label" x={p.x} y={248} textAnchor="middle">{p.label.slice(5)}</text>
      ))}
    </svg>
  );
}
