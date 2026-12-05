import { useRef } from "react";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/Table";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { useAnalyticsData } from "./api";
import { CategoryBarChart, RevenueTrendChart } from "./charts";
import { DashboardIllustration } from "./DashboardIllustration";

function renderDigits(text: string, startDelay = 0.15, step = 0.045) {
  return text.split("").map((ch, i) => (
    <span key={i} className="digit" style={{ animationDelay: `${startDelay + i * step}s` }}>{ch}</span>
  ));
}

export function DashboardPage() {
  const heroRef = useRef<HTMLDivElement>(null);
  const illoRef = useRef<HTMLDivElement>(null);
  const {
    loading, revenue, cogs, grossProfit, totalExpenses, netProfit, inventoryValue,
    categoryData, trendData, topProducts, lowStockCount, productCount,
  } = useAnalyticsData();

  function handleMouseMove(e: React.MouseEvent<HTMLDivElement>) {
    const el = heroRef.current;
    const glow = el?.querySelector<HTMLDivElement>(".cursor-glow");
    if (!el || !glow) return;
    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    glow.style.left = `${x}px`;
    glow.style.top = `${y}px`;

    if (illoRef.current) {
      const cx = rect.width / 2, cy = rect.height / 2;
      const dx = (x - cx) / cx, dy = (y - cy) / cy;
      illoRef.current.style.transform = `translate(${dx * -10}px, ${dy * -8}px)`;
    }
  }

  const netLabel = `${netProfit < 0 ? "−" : ""}${Math.abs(netProfit).toFixed(2)}`;

  return (
    <div className="page-curtain-wrap">
      <PageCurtain />

      <div className="dash-hero" ref={heroRef} onMouseMove={handleMouseMove}>
        <div className="ghost-text">SHOPSCOPE</div>
        <div className="cursor-glow" />

        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Net Profit · This Period</div>
          <h1 className="hero-number tabular" style={{ fontSize: "clamp(52px, 6.8vw, 98px)", margin: "14px 0 10px" }}>
            <span style={{ fontSize: "0.42em", WebkitTextFillColor: "var(--text-muted)", fontWeight: 600, marginRight: 6 }}>Rs</span>
            {loading ? "—" : renderDigits(netLabel)}
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.9s" }}>
            {netProfit < 0 ? "Expenses outpaced gross profit this period" : "Profit holding steady this period"}
          </p>

          <div className="ticker-row soft-in" style={{ animationDelay: "1.1s" }}>
            <div className="ticker-item"><span className="ticker-label">Revenue</span><span className="ticker-value tabular">{revenue.toFixed(2)}</span></div>
            <div className="ticker-item"><span className="ticker-label">Cost of Goods</span><span className="ticker-value tabular">{cogs.toFixed(2)}</span></div>
            <div className="ticker-item"><span className="ticker-label">Gross Profit</span><span className="ticker-value tabular">{grossProfit.toFixed(2)}</span></div>
            <div className="ticker-item"><span className="ticker-label">Inventory Value</span><span className="ticker-value tabular">{inventoryValue.toFixed(2)}</span></div>
          </div>
        </div>

        <div className="dash-illustration" ref={illoRef}>
          <DashboardIllustration />
        </div>
      </div>

      <div className="dash-panels">
        <div className="panel"><h2>Revenue by category</h2>{loading ? <p className="muted">Loading…</p> : <CategoryBarChart data={categoryData} />}</div>
        <div className="panel"><h2>Store-wide revenue trend</h2>{loading ? <p className="muted">Loading…</p> : <RevenueTrendChart data={trendData} />}</div>
      </div>

      <div style={{ marginBottom: 36 }}>
        <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 4 }}>Top products</h2>
        <p className="muted" style={{ fontSize: 13, marginBottom: 16 }}>Ranked by revenue this period.</p>
        {loading ? <p className="muted">Loading…</p> : !topProducts.length ? (
          <EmptyState title="No sales yet" />
        ) : (
          <Table>
            <THead><TR><TH>Product</TH><TH>Category</TH><TH style={{ textAlign: "right" }}>Revenue</TH></TR></THead>
            <TBody>
              {topProducts.map((p) => (
                <TR key={p.name}><TD>{p.name}</TD><TD className="muted">{p.category}</TD><TD className="tabular" style={{ textAlign: "right" }}>{p.revenue.toFixed(2)}</TD></TR>
              ))}
            </TBody>
          </Table>
        )}
      </div>

      <div className="marquee-wrap">
        <div className="marquee-track">
          {[0, 1].map((rep) => (
            <span key={rep} style={{ display: "flex" }}>
              <span>{lowStockCount} products flagged <b>low stock</b></span>
              <span><b>{productCount}</b> products tracked store-wide</span>
              <span>Net profit: <b className="tabular">Rs {netLabel}</b></span>
              <span>Gross profit: <b className="tabular">{grossProfit.toFixed(2)}</b></span>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
