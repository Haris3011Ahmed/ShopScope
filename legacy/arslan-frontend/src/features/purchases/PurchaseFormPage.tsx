import { useState } from "react";
import { PackagePlus } from "lucide-react";
import { Field, Input, NativeSelect } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { StampBurst } from "@/components/ui/StampBurst";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { useApiGet, useApiMutation } from "@/lib/use-api";
import { inventoryApi } from "@/features/inventory/api";
import { purchasesApi } from "./api";
import { PurchaseHistoryTable } from "./PurchaseHistoryPage";
import { PurchaseImpactPreview } from "./PurchaseImpactPreview";
import { RestockIllustration } from "./RestockIllustration";

export function PurchaseFormPage() {
  const { data: products, refetch: refetchProducts } = useApiGet(() => inventoryApi.listProducts(), []);
  const { data: history } = useApiGet(() => purchasesApi.history(), []);
  const createPurchase = useApiMutation(purchasesApi.create);

  const [productId, setProductId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unitCost, setUnitCost] = useState("");
  const [supplier, setSupplier] = useState("");
  const [note, setNote] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [showStamp, setShowStamp] = useState(false);
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });

  const selectedProduct = products?.find((p) => String(p.id) === productId);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const res = await createPurchase.mutate({
      product_id: Number(productId), quantity: Number(quantity), unit_cost: Number(unitCost),
      supplier: supplier || undefined, note: note || undefined,
    });
    if (res) {
      setQuantity(""); setUnitCost(""); setSupplier(""); setNote("");
      refetchProducts();
      setRefreshKey((k) => k + 1);
      setShowStamp(true);
    }
  }

  const totalUnits = history?.reduce((s, p) => s + p.quantity, 0) ?? 0;
  const totalCapital = history?.reduce((s, p) => s + p.quantity * p.unit_cost, 0) ?? 0;
  const avgPurchaseSize = history?.length ? totalUnits / history.length : 0;
  const lastRestockDate = history?.length
    ? new Date(Math.max(...history.map((p) => new Date(p.created_at).getTime()))).toLocaleDateString()
    : "—";

  return (
    <div className="page-curtain-wrap" onMouseMove={(e) => {
      const rect = e.currentTarget.getBoundingClientRect();
      setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
    }}>
      <PageCurtain />
      <div className="cursor-glow" style={{ left: glowPos.x, top: glowPos.y }} />

      <div className="dash-hero" style={{ position: "relative" }}>
        <div className="ghost-text">RESTOCK</div>

        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Capital Deployed · Restocking</div>
          <h1 className="hero-number tabular" style={{ fontSize: "clamp(48px, 6vw, 86px)", margin: "14px 0 10px" }}>
            <span style={{ fontSize: "0.42em", WebkitTextFillColor: "var(--text-muted)", fontWeight: 600, marginRight: 6 }}>Rs</span>
            <AnimatedNumber text={totalCapital.toFixed(2)} />
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.9s" }}>
            Total invested in stock across {history?.length ?? 0} recorded purchases
          </p>

          <div className="ticker-row soft-in" style={{ animationDelay: "1.1s" }}>
            <div className="ticker-item"><span className="ticker-label">Purchases logged</span><span className="ticker-value tabular">{history?.length ?? 0}</span></div>
            <div className="ticker-item"><span className="ticker-label">Units restocked</span><span className="ticker-value tabular">{totalUnits}</span></div>
            <div className="ticker-item"><span className="ticker-label">Avg. purchase size</span><span className="ticker-value tabular">{avgPurchaseSize.toFixed(1)}</span></div>
            <div className="ticker-item"><span className="ticker-label">Last restock</span><span className="ticker-value">{lastRestockDate}</span></div>
          </div>
        </div>

        <div className="dash-illustration"><RestockIllustration /></div>
      </div>

      <div className="grid-2" style={{ alignItems: "start", marginBottom: 36 }}>
        <div className="panel">
          <h2><PackagePlus size={16} style={{ marginRight: 2 }} /> New purchase</h2>
          <form onSubmit={handleSubmit} className="stack">
            <div className="form-field-in" style={{ animationDelay: "0.05s" }}>
              <Field label="Product">
                <NativeSelect
                  options={[{ value: "", label: "Select product" }, ...(products ?? []).map((p) => ({ value: String(p.id), label: `${p.name} (${p.stock_quantity} in stock)` }))]}
                  value={productId} onChange={(e) => setProductId(e.target.value)} required
                />
              </Field>
            </div>
            <div className="grid-2 form-field-in" style={{ animationDelay: "0.11s" }}>
              <Field label="Quantity"><Input type="number" min={1} value={quantity} onChange={(e) => setQuantity(e.target.value)} required /></Field>
              <Field label="Unit cost"><Input type="number" step="0.01" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} required /></Field>
            </div>
            <div className="form-field-in" style={{ animationDelay: "0.17s" }}>
              <Field label="Supplier (optional)"><Input value={supplier} onChange={(e) => setSupplier(e.target.value)} /></Field>
            </div>
            <div className="form-field-in" style={{ animationDelay: "0.23s" }}>
              <Field label="Note (optional)"><Input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
            </div>
            <Button type="submit" disabled={createPurchase.isPending || !productId} className={!createPurchase.isPending ? "btn-glow" : ""}>
              {createPurchase.isPending ? "Recording…" : "Record purchase"}
            </Button>
          </form>
        </div>

        <div className="panel form-field-in" style={{ animationDelay: "0.3s" }}>
          <h2>Cost impact preview</h2>
          {selectedProduct ? (
            <PurchaseImpactPreview
              currentStock={selectedProduct.stock_quantity}
              currentAvgCost={selectedProduct.cost_price}
              quantity={Number(quantity) || 0}
              unitCost={Number(unitCost) || 0}
            />
          ) : (
            <p className="muted" style={{ fontSize: 13 }}>Select a product to preview how this purchase affects its average cost.</p>
          )}
        </div>
      </div>

      <div>
        <h2 style={{ fontSize: 18, fontWeight: 600, marginBottom: 10 }}>Purchase history</h2>
        <PurchaseHistoryTable refreshKey={refreshKey} />
      </div>

      {showStamp && <StampBurst message="Stock restocked" onDone={() => setShowStamp(false)} />}
    </div>
  );
}
