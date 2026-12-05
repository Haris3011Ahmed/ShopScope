import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Minus, Plus, Trash2, ShoppingBag } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input, NativeSelect } from "@/components/ui/Field";
import { SuccessBurst } from "@/components/ui/SuccessBurst";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { useCartStore } from "@/lib/cart-store";
import { useApiMutation } from "@/lib/use-api";
import { salesApi } from "./api";

export function CartPanel({ onSaleComplete }: { onSaleComplete: () => void }) {
  const { items, removeItem, updateQuantity, clearCart, total } = useCartStore();
  const createSale = useApiMutation(salesApi.create);
  const navigate = useNavigate();

  const [paymentMethod, setPaymentMethod] = useState("cash");
  const [customerName, setCustomerName] = useState("");
  const [completedSaleId, setCompletedSaleId] = useState<number | null>(null);

  async function handleCheckout() {
    const res = await createSale.mutate({
      items: items.map((i) => ({ product_id: i.productId, quantity: i.quantity })),
      payment_method: paymentMethod,
      customer_name: customerName || undefined,
    });
    if (res) {
      clearCart();
      onSaleComplete();
      setCompletedSaleId(res.id);
    }
  }

  const totalStr = total().toFixed(2);

  return (
    <div className="cart-panel soft-in" style={{ animationDelay: "0.4s" }}>
      <div className="cart-header-row">
        <div className="cart-header-icon"><ShoppingBag size={15} /></div>
        <div className="cart-title">Cart</div>
        {items.length > 0 && <span className="cart-count-badge">{items.length}</span>}
      </div>

      <div className="cart-scroll">
        {items.length === 0 && (
          <div className="cart-empty-wrap">
            <div className="cart-empty-icon-circle"><ShoppingBag size={22} /></div>
            <p className="cart-empty">Cart is empty</p>
          </div>
        )}
        {items.map((item) => (
          <div key={item.productId} className="cart-row cart-row-in">
            <div className="cart-row-info">
              <div className="cart-row-name">{item.name}</div>
              <div className="cart-row-sub tabular">{item.unitPrice.toFixed(2)} × {item.quantity}</div>
            </div>
            <div className="qty-controls">
              <Button variant="icon" size="sm" onClick={() => updateQuantity(item.productId, item.quantity - 1)}><Minus size={12} /></Button>
              <span>{item.quantity}</span>
              <Button variant="icon" size="sm" onClick={() => updateQuantity(item.productId, item.quantity + 1)}><Plus size={12} /></Button>
              <Button variant="icon" size="sm" onClick={() => removeItem(item.productId)} style={{ color: "var(--danger)" }}><Trash2 size={12} /></Button>
            </div>
          </div>
        ))}
      </div>

      <div className="cart-footer">
        <Input placeholder="Customer name (optional)" value={customerName} onChange={(e) => setCustomerName(e.target.value)} />
        <NativeSelect
          options={[{ value: "cash", label: "Cash" }, { value: "card", label: "Card" }]}
          value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}
        />
        <div className="cart-total-row">
          <span>Total</span>
          <AnimatedNumber key={totalStr} text={totalStr} className="cart-total-value tabular" />
        </div>
        {createSale.error && <p style={{ color: "var(--danger)", fontSize: 13 }}>{createSale.error.response.data?.detail ?? "Checkout failed"}</p>}
        <Button
          size="lg"
          disabled={items.length === 0 || createSale.isPending}
          onClick={handleCheckout}
          className={items.length > 0 ? "btn-glow" : ""}
        >
          {createSale.isPending ? "Processing…" : "Complete sale"}
        </Button>
      </div>

      {completedSaleId !== null && (
        <SuccessBurst message="Sale complete" onDone={() => navigate(`/sales/${completedSaleId}`)} />
      )}
    </div>
  );
}
