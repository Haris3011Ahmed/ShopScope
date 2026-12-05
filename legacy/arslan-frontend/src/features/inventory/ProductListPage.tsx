import { useState } from "react";
import { Boxes, Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input, NativeSelect } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/Table";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { StatStrip } from "@/components/ui/StatStrip";
import { CategoryBadge } from "@/components/ui/CategoryBadge";
import { StockGauge } from "@/components/ui/StockGauge";
import { Thumb } from "@/components/ui/Thumb";
import { useApiGet, useApiMutation } from "@/lib/use-api";
import { inventoryApi, type ProductFull } from "./api";
import { ProductForm } from "./ProductForm";
import { LowStockWidget } from "./LowStockWidget";

export function ProductListPage() {
  const [search, setSearch] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const { data: categories } = useApiGet(() => inventoryApi.listCategories(), []);
  const { data: products, loading, refetch } = useApiGet(
    () => inventoryApi.listProducts({ search: search || undefined, category_id: categoryId ? Number(categoryId) : undefined }),
    [search, categoryId]
  );
  const deleteProduct = useApiMutation(inventoryApi.deleteProduct);
  const [editing, setEditing] = useState<ProductFull | null>(null);
  const [creating, setCreating] = useState(false);

  const categoryNameById = new Map((categories ?? []).map((c) => [c.id, c.name]));

  function handleDone() { setCreating(false); setEditing(null); refetch(); }

  async function handleDelete(id: number) {
    const res = await deleteProduct.mutate(id);
    if (res !== undefined) refetch();
  }

  const lowStockShown = products?.filter((p) => p.stock_quantity <= p.min_threshold).length ?? 0;
  const inventoryValueShown = products?.reduce((s, p) => s + p.sell_price * p.stock_quantity, 0) ?? 0;

  return (
    <div className="page-curtain-wrap">
      <PageCurtain />

      <PageHeader
        icon={<Boxes size={22} />}
        eyebrow="Inventory"
        title="Product & Stock"
        subtitle="Track catalog health across every category."
        action={<Button onClick={() => setCreating(true)} className="btn-glow"><Plus size={16} /> Add product</Button>}
      />

      <LowStockWidget />

      {!loading && products && (
        <StatStrip
          items={[
            { label: "Products shown", value: String(products.length) },
            { label: "Low stock", value: String(lowStockShown) },
            { label: "Inventory value", value: inventoryValueShown.toFixed(2) },
          ]}
        />
      )}

      <div className="toolbar soft-in" style={{ animationDelay: "0.35s" }}>
        <div className="search-wrap" style={{ maxWidth: 240 }}>
          <Search size={15} className="search-icon" />
          <Input placeholder="Search products…" value={search} onChange={(e) => setSearch(e.target.value)} className="search-input" />
        </div>
        <NativeSelect
          options={[{ value: "", label: "All categories" }, ...(categories ?? []).map((c) => ({ value: String(c.id), label: c.name }))]}
          value={categoryId} onChange={(e) => setCategoryId(e.target.value)}
        />
      </div>

      {loading ? (
        <div className="stack">
          {Array.from({ length: 5 }).map((_, i) => <div key={i} className="skeleton-row" />)}
        </div>
      ) : !products?.length ? (
        <EmptyState title="No products found" desc="Add your first product or adjust the filters." icon={<Boxes size={22} />} />
      ) : (
        <Table>
          <THead><TR><TH>Product</TH><TH>Category</TH><TH>Cost</TH><TH>Sell price</TH><TH style={{ minWidth: 140 }}>Stock health</TH><TH /></TR></THead>
          <TBody>
            {products.map((p, i) => (
              <TR key={p.id} className="t-row-in-left" style={{ animationDelay: `${i * 0.045}s` }}>
                <TD>
                  <div className="cat-name-cell">
                    <Thumb name={p.name} />
                    <span>{p.name}</span>
                  </div>
                </TD>
                <TD><CategoryBadge name={categoryNameById.get(p.category_id) ?? "—"} /></TD>
                <TD className="tabular muted">{p.cost_price.toFixed(2)}</TD>
                <TD className="tabular" style={{ color: "var(--accent)", fontWeight: 600 }}>{p.sell_price.toFixed(2)}</TD>
                <TD><StockGauge quantity={p.stock_quantity} threshold={p.min_threshold} /></TD>
                <TD>
                  <div className="row-actions">
                    <Button size="sm" variant="outline" onClick={() => setEditing(p)}>Edit</Button>
                    <Button size="sm" variant="danger" onClick={() => handleDelete(p.id)}>Delete</Button>
                  </div>
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="Add product"><ProductForm onDone={handleDone} /></Modal>
      <Modal open={!!editing} onClose={() => setEditing(null)} title="Edit product">
        {editing && <ProductForm product={editing} onDone={handleDone} />}
      </Modal>
    </div>
  );
}
