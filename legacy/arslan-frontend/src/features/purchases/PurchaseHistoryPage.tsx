import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/Table";
import { EmptyState } from "@/components/ui/EmptyState";
import { Thumb } from "@/components/ui/Thumb";
import { useApiGet } from "@/lib/use-api";
import { inventoryApi } from "@/features/inventory/api";
import { purchasesApi, type Purchase } from "./api";

function CostDelta({ purchase, previous }: { purchase: Purchase; previous?: Purchase }) {
  if (!previous) return <span className="cost-delta cost-delta-first">first purchase</span>;
  const delta = purchase.unit_cost - previous.unit_cost;
  if (Math.abs(delta) < 0.005) return <span className="cost-delta cost-delta-flat">— flat</span>;
  const up = delta > 0;
  return (
    <span className={`cost-delta ${up ? "cost-delta-up" : "cost-delta-down"}`}>
      {up ? "▲" : "▼"} {Math.abs(delta).toFixed(2)} vs last
    </span>
  );
}

export function PurchaseHistoryTable({ productId, refreshKey }: { productId?: number; refreshKey?: number }) {
  const { data: purchases, loading } = useApiGet(() => purchasesApi.history(productId), [productId, refreshKey]);
  const { data: products } = useApiGet(() => inventoryApi.listProducts(), []);

  if (loading) return (
    <div className="stack">{Array.from({ length: 3 }).map((_, i) => <div key={i} className="skeleton-row" />)}</div>
  );
  if (!purchases?.length) return <EmptyState title="No purchases recorded yet" />;

  const productNameById = new Map((products ?? []).map((p) => [p.id, p.name]));

  // chronological order per product, so we can compute a "vs previous purchase of this product" delta
  const sortedChrono = [...purchases].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  const previousByProduct = new Map<number, Purchase>();
  const previousMap = new Map<number, Purchase | undefined>(); // purchase.id -> previous purchase for that product
  sortedChrono.forEach((p) => {
    previousMap.set(p.id, previousByProduct.get(p.product_id));
    previousByProduct.set(p.product_id, p);
  });

  const displayOrder = [...purchases].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());

  return (
    <Table>
      <THead><TR><TH>Product</TH><TH>Date</TH><TH>Qty</TH><TH>Unit cost</TH><TH>Cost trend</TH><TH>Supplier</TH></TR></THead>
      <TBody>
        {displayOrder.map((p, i) => {
          const name = productNameById.get(p.product_id) ?? `Product #${p.product_id}`;
          return (
            <TR key={p.id} className="t-row-in-left" style={{ animationDelay: `${i * 0.045}s` }}>
              <TD>
                <div className="cat-name-cell"><Thumb name={name} size={32} /><span>{name}</span></div>
              </TD>
              <TD>{new Date(p.created_at).toLocaleDateString()}</TD>
              <TD className="tabular">{p.quantity}</TD>
              <TD className="tabular" style={{ fontWeight: 600 }}>{p.unit_cost.toFixed(2)}</TD>
              <TD><CostDelta purchase={p} previous={previousMap.get(p.id)} /></TD>
              <TD className="muted">
                {p.supplier ? (
                  <span className="supplier-chip"><Thumb name={p.supplier} size={20} /> {p.supplier}</span>
                ) : "—"}
              </TD>
            </TR>
          );
        })}
      </TBody>
    </Table>
  );
}
