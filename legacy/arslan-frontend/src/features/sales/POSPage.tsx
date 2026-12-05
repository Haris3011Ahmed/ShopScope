import { useRef, useState } from "react";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/Field";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { useApiGet } from "@/lib/use-api";
import { inventoryApi } from "@/features/inventory/api";
import { useCartStore } from "@/lib/cart-store";
import { CartPanel } from "./CartPanel";
import { ProductCard } from "./ProductCard";
import { POSIllustration } from "./POSIllustration";

export function POSPage() {
  const [search, setSearch] = useState("");
  const { data: products, loading, refetch } = useApiGet(() => inventoryApi.listPOSProducts(search), [search]);
  const addItem = useCartStore((s) => s.addItem);
  const cartItems = useCartStore((s) => s.items);
  const cartTotal = useCartStore((s) => s.total());
  const gridRef = useRef<HTMLDivElement>(null);
  const [glowPos, setGlowPos] = useState({ x: -200, y: -200 });

  function handleGridMouseMove(e: React.MouseEvent<HTMLDivElement>) {
    const rect = gridRef.current?.getBoundingClientRect();
    if (!rect) return;
    setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
  }

  const avgPrice = products?.length ? products.reduce((s, p) => s + p.sell_price, 0) / products.length : 0;

  return (
    <div className="page-curtain-wrap pos-wrap">
      <PageCurtain />

      <div className="pos-main" ref={gridRef} onMouseMove={handleGridMouseMove}>
        <div className="pos-ambient-glow" style={{ left: glowPos.x, top: glowPos.y }} />

        <div className="dash-hero pos-hero">
          <div className="ghost-text">POS</div>
          <div className="dash-hero-text">
            <div className="hero-eyebrow"><span className="bar" /> Checkout</div>
            <h1 className="hero-number" style={{ fontSize: "clamp(32px, 4.2vw, 54px)", margin: "10px 0 8px" }}>
              Point of Sale
            </h1>
            <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.8s" }}>
              Scan, sell, and keep the line moving.
            </p>
            <div className="ticker-row soft-in" style={{ animationDelay: "1s" }}>
              <div className="ticker-item"><span className="ticker-label">Showing</span><span className="ticker-value tabular">{products?.length ?? 0}</span></div>
              <div className="ticker-item"><span className="ticker-label">In cart</span><span className="ticker-value tabular">{cartItems.length}</span></div>
              <div className="ticker-item"><span className="ticker-label">Cart total</span><span className="ticker-value tabular">{cartTotal.toFixed(2)}</span></div>
              <div className="ticker-item"><span className="ticker-label">Avg. price</span><span className="ticker-value tabular">{avgPrice.toFixed(2)}</span></div>
            </div>
          </div>
          <div className="dash-illustration"><POSIllustration /></div>
        </div>

        <div className="search-wrap soft-in" style={{ animationDelay: "1.15s" }}>
          <Search size={16} className="search-icon" />
          <Input placeholder="Search products…" value={search} onChange={(e) => setSearch(e.target.value)} className="search-input" />
        </div>

        {loading ? (
          <div className="skeleton-grid">
            {Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton-card" />)}
          </div>
        ) : !products?.length ? (
          <EmptyState title="No products match that search" icon={<Search size={22} />} />
        ) : (
          <div className="product-grid">
            {products.map((p, i) => (
              <ProductCard
                key={p.id}
                product={p}
                index={i}
                onAdd={() => addItem({ productId: p.id, name: p.name, unitPrice: p.sell_price, stockAvailable: p.stock_quantity })}
              />
            ))}
          </div>
        )}
      </div>

      <CartPanel onSaleComplete={refetch} />
    </div>
  );
}
