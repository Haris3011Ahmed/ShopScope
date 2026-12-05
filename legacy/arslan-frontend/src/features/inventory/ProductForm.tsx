import { useState } from "react";
import { Field, Input, NativeSelect } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { useApiGet, useApiMutation } from "@/lib/use-api";
import { inventoryApi, type ProductFull } from "./api";

export function ProductForm({ product, onDone }: { product?: ProductFull; onDone: () => void }) {
  const isEdit = !!product;
  const { data: categories } = useApiGet(() => inventoryApi.listCategories(), []);

  const [name, setName] = useState(product?.name ?? "");
  const [categoryId, setCategoryId] = useState(product?.category_id ? String(product.category_id) : "");
  const [costPrice, setCostPrice] = useState(product?.cost_price?.toString() ?? "");
  const [sellPrice, setSellPrice] = useState(product?.sell_price?.toString() ?? "");
  const [stockQuantity, setStockQuantity] = useState(product?.stock_quantity?.toString() ?? "0");
  const [minThreshold, setMinThreshold] = useState(product?.min_threshold?.toString() ?? "5");
  const [file, setFile] = useState<File | null>(null);

  const create = useApiMutation(inventoryApi.createProduct);
  const update = useApiMutation((data: Parameters<typeof inventoryApi.updateProduct>[1]) => inventoryApi.updateProduct(product!.id, data));
  const upload = useApiMutation((id: number, f: File) => inventoryApi.uploadImage(id, f));
  const pending = create.isPending || update.isPending;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const payload = {
      name, category_id: Number(categoryId), cost_price: Number(costPrice),
      sell_price: Number(sellPrice), stock_quantity: Number(stockQuantity), min_threshold: Number(minThreshold),
    };

    if (isEdit) {
      const { stock_quantity, ...editable } = payload;
      const res = await update.mutate(editable);
      if (res) { if (file) await upload.mutate(product!.id, file); onDone(); }
    } else {
      const res = await create.mutate(payload);
      if (res) { if (file) await upload.mutate(res.id, file); onDone(); }
    }
  }

  const fields = [
    <Field label="Product name" key="name"><Input value={name} onChange={(e) => setName(e.target.value)} required /></Field>,
    <Field label="Category" key="cat">
      <NativeSelect
        options={[{ value: "", label: "Select category" }, ...(categories ?? []).map((c) => ({ value: String(c.id), label: c.name }))]}
        value={categoryId} onChange={(e) => setCategoryId(e.target.value)} required
      />
    </Field>,
    <div className="grid-2" key="prices">
      <Field label="Cost price"><Input type="number" step="0.01" value={costPrice} onChange={(e) => setCostPrice(e.target.value)} required /></Field>
      <Field label="Sell price"><Input type="number" step="0.01" value={sellPrice} onChange={(e) => setSellPrice(e.target.value)} required /></Field>
    </div>,
    <div className="grid-2" key="stock">
      <Field label={isEdit ? "Starting stock (set via Purchases)" : "Starting stock"}>
        <Input type="number" value={stockQuantity} onChange={(e) => setStockQuantity(e.target.value)} disabled={isEdit} />
      </Field>
      <Field label="Low-stock threshold">
        <Input type="number" value={minThreshold} onChange={(e) => setMinThreshold(e.target.value)} required />
      </Field>
    </div>,
    <Field label="Product image" key="image">
      <div className="image-upload-field">
        <Input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </div>
    </Field>,
  ];

  return (
    <form onSubmit={handleSubmit} className="stack">
      {fields.map((f, i) => (
        <div key={i} className="form-field-in" style={{ animationDelay: `${i * 0.06}s` }}>{f}</div>
      ))}
      <Button type="submit" disabled={pending} className={!pending ? "btn-glow" : ""}>
        {pending ? "Saving…" : isEdit ? "Save changes" : "Add product"}
      </Button>
    </form>
  );
}
