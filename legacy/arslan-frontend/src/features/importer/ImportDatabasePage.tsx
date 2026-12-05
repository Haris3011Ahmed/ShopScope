import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatStrip } from "@/components/ui/StatStrip";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/Table";
import { useApiMutation } from "@/lib/use-api";
import { importerApi, type ImportApplyResponse, type ImportPreviewResponse } from "./api";

const SAMPLE_CSV = [
  "name,category,cost_price,sell_price,stock_quantity,min_threshold",
  "Nescafe Coffee 200g,Groceries,420,560,34,10",
  "Basmati Rice 5kg,Groceries,1100,1350,18,5",
  "Dior J'adore 50ml,Cosmetics,8200,10500,6,4",
  "A4 Notebook (200 pages),Stationery,85,140,60,15",
].join("\n");

export function ImportDatabasePage() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [applied, setApplied] = useState<ImportApplyResponse | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const previewMutation = useApiMutation(importerApi.preview);
  const applyMutation = useApiMutation(importerApi.apply);

  async function handleFileSelect(file: File | null | undefined) {
    if (!file) return;
    setSelectedFile(file);
    setPreview(null);
    setApplied(null);
    const res = await previewMutation.mutate(file);
    if (res) setPreview(res);
  }

  async function handleConfirmReplace() {
    if (!selectedFile) return;
    const res = await applyMutation.mutate(selectedFile);
    if (res) {
      setApplied(res);
      setConfirmOpen(false);
    }
  }

  function downloadTemplate() {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "shopscope_products_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  const activeError = applyMutation.error || previewMutation.error;
  const totalUnits = preview?.products.reduce((sum, p) => sum + p.stock_quantity, 0) ?? 0;
  const previewRows = preview?.products.slice(0, 100) ?? [];

  return (
    <div className="page-curtain-wrap">
      <PageCurtain />

      <PageHeader
        icon={<Database size={22} />}
        eyebrow="Database"
        title="Import Database"
        subtitle="Upload a CSV or Excel (.xlsx) file of categories and products to replace the active store database."
        action={
          <Button variant="outline" onClick={downloadTemplate}>
            <Download size={16} /> Sample CSV
          </Button>
        }
      />

      <div
        className="card"
        style={{
          padding: 24,
          marginBottom: 20,
          borderStyle: "solid",
          borderWidth: 1.5,
          borderColor: "var(--accent)",
          boxShadow: dragOver ? "0 0 0 3px var(--accent-soft-strong)" : undefined,
          background: dragOver ? "var(--surface-2)" : undefined,
          textAlign: "center",
          cursor: "pointer",
          transition: "box-shadow 0.2s ease, background-color 0.2s ease",
        }}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          void handleFileSelect(e.dataTransfer.files?.[0]);
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx"
          style={{ display: "none" }}
          onChange={(e) => {
            void handleFileSelect(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <FileSpreadsheet size={32} style={{ color: "var(--accent)" }} />
          <div style={{ fontWeight: 600, fontSize: 15 }}>
            {selectedFile ? selectedFile.name : "Drop a .csv or .xlsx file here, or click to browse"}
          </div>
          <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
            Required columns: <code>name</code>, <code>sell_price</code>. Optional:{" "}
            <code>category</code>, <code>cost_price</code>, <code>stock_quantity</code>,{" "}
            <code>min_threshold</code>.
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
            disabled={previewMutation.isPending}
          >
            <Upload size={14} /> {previewMutation.isPending ? "Reading file…" : "Choose file"}
          </Button>
        </div>
      </div>

      {activeError && (
        <div
          className="card"
          style={{
            padding: 14,
            marginBottom: 20,
            borderColor: "var(--danger, #dc2626)",
            display: "flex",
            alignItems: "center",
            gap: 10,
            color: "var(--danger, #dc2626)",
          }}
        >
          <AlertTriangle size={18} />
          <span>{activeError.message}</span>
        </div>
      )}

      {applied && (
        <div
          className="card"
          style={{
            padding: 16,
            marginBottom: 20,
            borderColor: "var(--success, #16a34a)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
            flexWrap: "wrap",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <CheckCircle2 size={20} style={{ color: "var(--success, #16a34a)" }} />
            <div>
              <div style={{ fontWeight: 600 }}>Current database updated</div>
              <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
                Imported {applied.products_imported} products across {applied.categories_imported}{" "}
                categories.
              </div>
            </div>
          </div>
          <Button onClick={() => navigate("/inventory")}>Open Catalog</Button>
        </div>
      )}

      {preview && (
        <>
          <StatStrip
            items={[
              { label: "Categories", value: String(preview.categories.length) },
              { label: "Products", value: String(preview.products.length) },
              { label: "Total stock units", value: String(totalUnits) },
            ]}
          />

          <div
            className="toolbar"
            style={{
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 12,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <span style={{ fontSize: 13, color: "var(--text-muted)", fontWeight: 500 }}>
                Categories:
              </span>
              {preview.categories.map((cat) => (
                <Badge key={cat} variant="accent">
                  {cat}
                </Badge>
              ))}
            </div>

            <Button
              onClick={() => setConfirmOpen(true)}
              disabled={applyMutation.isPending}
              className="btn-glow"
            >
              <Database size={16} />
              {applyMutation.isPending ? "Importing…" : "Set as Current Database"}
            </Button>
          </div>

          <Table>
            <THead>
              <TR>
                <TH>Product</TH>
                <TH>Category</TH>
                <TH>Cost Price</TH>
                <TH>Sell Price</TH>
                <TH>Stock</TH>
                <TH>Min Threshold</TH>
              </TR>
            </THead>
            <TBody>
              {previewRows.map((p, idx) => (
                <TR key={`${p.name}-${idx}`}>
                  <TD style={{ fontWeight: 500 }}>{p.name}</TD>
                  <TD>
                    <Badge>{p.category}</Badge>
                  </TD>
                  <TD>{p.cost_price.toFixed(2)}</TD>
                  <TD>{p.sell_price.toFixed(2)}</TD>
                  <TD>{p.stock_quantity}</TD>
                  <TD>{p.min_threshold}</TD>
                </TR>
              ))}
            </TBody>
          </Table>

          {preview.products.length > previewRows.length && (
            <div style={{ marginTop: 10, fontSize: 13, color: "var(--text-muted)" }}>
              Showing first {previewRows.length} of {preview.products.length} products. All{" "}
              {preview.products.length} products will be imported.
            </div>
          )}
        </>
      )}

      {!preview && !previewMutation.isPending && !activeError && (
        <EmptyState
          title="No file loaded yet"
          desc="Select a CSV or Excel (.xlsx) file above to preview its categories and products before replacing the current database."
        />
      )}

      <Modal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Replace current database?"
      >
        <p style={{ marginTop: 0, fontSize: 14, lineHeight: 1.5, color: "var(--text-muted)" }}>
          This will replace all existing categories and products (and clear linked sales, purchases,
          and returns) with the <strong>{preview?.products.length ?? 0}</strong> products and{" "}
          <strong>{preview?.categories.length ?? 0}</strong> categories from{" "}
          <strong>{selectedFile?.name}</strong>. Staff accounts will be kept.
        </p>
        <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 20 }}>
          <Button variant="outline" onClick={() => setConfirmOpen(false)}>
            Cancel
          </Button>
          <Button
            variant="danger"
            onClick={() => void handleConfirmReplace()}
            disabled={applyMutation.isPending}
          >
            {applyMutation.isPending ? "Replacing…" : "Confirm & Replace Database"}
          </Button>
        </div>
      </Modal>
    </div>
  );
}
