import { useRef } from "react";
import type { ProductSaleView } from "@/features/inventory/api";

interface ProductCardProps {
  product: ProductSaleView;
  index: number;
  onAdd: () => void;
}

export function ProductCard({ product: p, index, onAdd }: ProductCardProps) {
  const ref = useRef<HTMLButtonElement>(null);
  const outOfStock = p.stock_quantity <= 0;
  const lowStock = p.stock_quantity > 0 && p.stock_quantity <= 5;

  function handleMouseMove(e: React.MouseEvent<HTMLButtonElement>) {
    const el = ref.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    el.style.transform = `perspective(600px) rotateX(${y * -8}deg) rotateY(${x * 8}deg) translateY(-4px)`;
  }
  function handleMouseLeave() {
    if (ref.current) ref.current.style.transform = "perspective(600px) rotateX(0) rotateY(0) translateY(0)";
  }

  return (
    <button
      ref={ref}
      className={`product-card product-card-v2 ${outOfStock ? "out-of-stock" : ""}`}
      style={{ animationDelay: `${Math.min(index * 0.03, 0.45)}s` }}
      disabled={outOfStock}
      onClick={onAdd}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      {outOfStock && <span className="oos-ribbon">Out of stock</span>}
      <div className="product-thumb product-thumb-v2">
        <span>{p.name.charAt(0).toUpperCase()}</span>
        {!outOfStock && <span className="price-tag tabular">{p.sell_price.toFixed(2)}</span>}
      </div>
      <div className="product-name">{p.name}</div>
      <div className="product-stock" style={lowStock ? { color: "var(--warning)" } : undefined}>
        {p.stock_quantity} in stock
      </div>
    </button>
  );
}
