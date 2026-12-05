import { useParams } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { useApiGet } from "@/lib/use-api";
import { salesApi } from "./api";

export function ReceiptView() {
  const { id } = useParams();
  const { data: sale, loading } = useApiGet(() => salesApi.get(Number(id)), [id]);

  if (loading) return <p className="muted">Loading receipt…</p>;
  if (!sale) return <p className="muted">Receipt not found.</p>;

  return (
    <div className="receipt-wrap">
      <div className="panel">
        <h2>Receipt #{sale.id}</h2>
        <p className="muted" style={{ fontSize: 13, marginBottom: 16 }}>
          {new Date(sale.created_at).toLocaleString()} · {sale.cashier_name}
        </p>
        <div className="receipt-items">
          {sale.items.map((item, i) => (
            <div key={i} className="receipt-item-row">
              <span>{item.product_name} × {item.quantity}</span>
              <span className="tabular">{item.subtotal.toFixed(2)}</span>
            </div>
          ))}
        </div>
        <div className="receipt-total-row"><span>Total</span><span className="tabular">{sale.total_amount.toFixed(2)}</span></div>
        <p className="muted" style={{ fontSize: 12, textTransform: "capitalize", marginBottom: 4 }}>Paid via {sale.payment_method}</p>
        {sale.customer_name && <p className="muted" style={{ fontSize: 12, marginBottom: 14 }}>Customer: {sale.customer_name}</p>}
        <Button variant="outline" onClick={() => window.print()}>Print receipt</Button>
      </div>
    </div>
  );
}
