import { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { Input, Textarea } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { useApiMutation } from "@/lib/use-api";
import { salesApi, type SaleReceipt } from "@/features/sales/api";
import { returnsApi } from "./api";
import { ReturnsIllustration } from "./ReturnsIllustration";

export function ReturnsPage() {
  const [saleIdInput, setSaleIdInput] = useState("");
  const [sale, setSale] = useState<SaleReceipt | null>(null);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [reason, setReason] = useState("");
  const [success, setSuccess] = useState(false);
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });

  const lookup = useApiMutation((id: number) => salesApi.get(id));
  const createReturn = useApiMutation(returnsApi.create);

  async function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    setSuccess(false);
    setLookupError(null);
    setQuantities({});
    const res = await lookup.mutate(Number(saleIdInput));
    if (res) setSale(res);
    else setLookupError("Sale not found.");
  }

  async function handleSubmitReturn() {
    if (!sale) return;
    const items = Object.entries(quantities).filter(([, qty]) => qty > 0).map(([pid, qty]) => ({ product_id: Number(pid), quantity: qty }));
    const res = await createReturn.mutate({ sale_id: sale.id, items, reason: reason || undefined });
    if (res) { setSuccess(true); setQuantities({}); setReason(""); }
  }

  return (
    <div
      className="page-curtain-wrap"
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
      }}
    >
      <PageCurtain />
      <div className="cursor-glow" style={{ left: glowPos.x, top: glowPos.y }} />

      <div className="dash-hero">
        <div className="ghost-text">RETURNS</div>
        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Service</div>
          <h1 className="hero-number" style={{ fontSize: "clamp(40px, 5.4vw, 72px)", margin: "10px 0 8px" }}>
            Customer Returns
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.8s" }}>
            Look up a sale to reverse part or all of it.
          </p>
        </div>
        <div className="dash-illustration"><ReturnsIllustration /></div>
      </div>

      <div className="stack" style={{ maxWidth: 480 }}>
        <form onSubmit={handleLookup} style={{ display: "flex", gap: 8 }}>
          <Input placeholder="Sale / receipt ID" value={saleIdInput} onChange={(e) => setSaleIdInput(e.target.value)} />
          <Button type="submit">Look up</Button>
        </form>

        {lookupError && <p style={{ color: "var(--danger)", fontSize: 13 }}>{lookupError}</p>}

        {sale && (
          <div className="panel">
            <h2>Sale #{sale.id}</h2>
            <div className="stack">
              {sale.items.map((item) => (
                <div key={item.product_id} className="flex-between">
                  <span style={{ fontSize: 13 }}>{item.product_name} (bought {item.quantity})</span>
                  <Input
                    type="number" min={0} max={item.quantity} style={{ width: 80 }}
                    value={quantities[item.product_id] ?? 0}
                    onChange={(e) => setQuantities((q) => ({ ...q, [item.product_id]: Number(e.target.value) }))}
                  />
                </div>
              ))}
              <Textarea placeholder="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} />
              {success && <p className="success-note"><CheckCircle2 size={14} /> Return processed.</p>}
              <Button onClick={handleSubmitReturn} disabled={createReturn.isPending}>
                {createReturn.isPending ? "Processing…" : "Process return"}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
