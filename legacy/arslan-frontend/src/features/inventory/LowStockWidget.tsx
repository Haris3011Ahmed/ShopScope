import { AlertTriangle } from "lucide-react";
import { useApiGet } from "@/lib/use-api";
import { inventoryApi } from "./api";

export function LowStockWidget() {
  const { data: products } = useApiGet(() => inventoryApi.lowStock(), []);
  if (!products || products.length === 0) return null;

  return (
    <div className="low-stock-banner">
      <div className="low-stock-icon-wrap">
        <AlertTriangle size={18} />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="title">
          {products.length} product{products.length > 1 ? "s" : ""} running low
        </div>
        <div className="chips">
          {products.map((p, i) => (
            <span key={p.id} className="low-stock-chip" style={{ animationDelay: `${0.1 + i * 0.06}s` }}>
              {p.name} <b className="tabular">· {p.stock_quantity} left</b>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
