import { useState } from "react";
import { Receipt as ReceiptIcon, Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/Table";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { CategoryBadge } from "@/components/ui/CategoryBadge";
import { CompositionBar } from "@/components/ui/CompositionBar";
import { InkStampBurst } from "@/components/ui/InkStampBurst";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { categoryColors } from "@/lib/category-color";
import { useApiGet, useApiMutation } from "@/lib/use-api";
import { expensesApi } from "./api";
import { ExpenseIllustration } from "./ExpenseIllustration";

export function ExpenseLogPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const { data: expenses, loading, refetch } = useApiGet(() => expensesApi.list(dateFrom || undefined, dateTo || undefined), [dateFrom, dateTo]);
  const deleteExpense = useApiMutation(expensesApi.delete);
  const [creating, setCreating] = useState(false);
  const [showStamp, setShowStamp] = useState(false);
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });

  async function handleDelete(id: number) {
    const res = await deleteExpense.mutate(id);
    if (res !== undefined) refetch();
  }

  const totalOutflow = expenses?.reduce((s, e) => s + e.amount, 0) ?? 0;
  const entryCount = expenses?.length ?? 0;
  const highest = expenses?.length ? Math.max(...expenses.map((e) => e.amount)) : 0;
  const average = entryCount ? totalOutflow / entryCount : 0;

  const byCategory = new Map<string, number>();
  expenses?.forEach((e) => byCategory.set(e.category, (byCategory.get(e.category) ?? 0) + e.amount));
  const categorySegments = Array.from(byCategory.entries()).map(([label, value]) => ({
    label, value: Number(value.toFixed(2)), color: categoryColors(label)[0],
  }));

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
        <div className="ghost-text">OUTFLOW</div>

        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Total Outflow · This Period</div>
          <h1 className="hero-number tabular" style={{ fontSize: "clamp(48px, 6vw, 86px)", margin: "14px 0 10px" }}>
            <span style={{ fontSize: "0.42em", WebkitTextFillColor: "var(--text-muted)", fontWeight: 600, marginRight: 6 }}>Rs</span>
            <AnimatedNumber text={totalOutflow.toFixed(2)} />
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.9s" }}>
            Spread across {entryCount} logged expense{entryCount === 1 ? "" : "s"}
          </p>

          <div className="ticker-row soft-in" style={{ animationDelay: "1.1s" }}>
            <div className="ticker-item"><span className="ticker-label">Entries</span><span className="ticker-value tabular">{entryCount}</span></div>
            <div className="ticker-item"><span className="ticker-label">Categories</span><span className="ticker-value tabular">{byCategory.size}</span></div>
            <div className="ticker-item"><span className="ticker-label">Average</span><span className="ticker-value tabular">{average.toFixed(2)}</span></div>
            <div className="ticker-item"><span className="ticker-label">Highest single</span><span className="ticker-value tabular">{highest.toFixed(2)}</span></div>
          </div>

          {categorySegments.length > 0 && (
            <div className="form-field-in" style={{ animationDelay: "1.3s", marginTop: 20, maxWidth: 420 }}>
              <CompositionBar segments={categorySegments} />
            </div>
          )}
        </div>

        <div className="dash-illustration"><ExpenseIllustration /></div>
      </div>

      <div className="page-header" style={{ marginTop: 12 }}>
        <h2 style={{ fontSize: 18, fontWeight: 600 }}>Expense log</h2>
        <Button onClick={() => setCreating(true)} className="btn-glow"><Plus size={16} /> Log expense</Button>
      </div>

      <div className="toolbar">
        <Input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <Input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
      </div>

      {loading ? (
        <div className="stack">{Array.from({ length: 4 }).map((_, i) => <div key={i} className="skeleton-row" />)}</div>
      ) : !expenses?.length ? (
        <EmptyState title="No expenses logged" desc="Track rent, utilities, and other costs here." icon={<ReceiptIcon size={22} />} />
      ) : (
        <Table>
          <THead><TR><TH>Date</TH><TH>Category</TH><TH>Amount</TH><TH>Description</TH><TH /></TR></THead>
          <TBody>
            {expenses.map((exp, i) => (
              <TR key={exp.id} className="t-row-in-left" style={{ animationDelay: `${i * 0.045}s` }}>
                <TD>{exp.date}</TD>
                <TD><CategoryBadge name={exp.category} /></TD>
                <TD className="tabular" style={{ color: "var(--danger)", fontWeight: 600 }}>{exp.amount.toFixed(2)}</TD>
                <TD className="muted">{exp.description ?? "—"}</TD>
                <TD><Button size="sm" variant="danger" onClick={() => handleDelete(exp.id)}>Delete</Button></TD>
              </TR>
            ))}
          </TBody>
        </Table>
      )}

      <ExpenseCreateModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={() => { setCreating(false); refetch(); setShowStamp(true); }}
      />

      {showStamp && <InkStampBurst message="Logged" onDone={() => setShowStamp(false)} />}
    </div>
  );
}

function ExpenseCreateModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const create = useApiMutation(expensesApi.create);
  const [category, setCategory] = useState("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const res = await create.mutate({ category, amount: Number(amount), description: description || undefined, date });
    if (res) { setCategory(""); setAmount(""); setDescription(""); onCreated(); }
  }

  return (
    <Modal open={open} onClose={onClose} title="Log expense">
      <form onSubmit={handleSubmit} className="stack">
        <div className="form-field-in" style={{ animationDelay: "0.04s" }}>
          <Field label="Category"><Input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="e.g. rent, utilities" required /></Field>
        </div>
        <div className="form-field-in" style={{ animationDelay: "0.1s" }}>
          <Field label="Amount"><Input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required /></Field>
        </div>
        <div className="form-field-in" style={{ animationDelay: "0.16s" }}>
          <Field label="Date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
        </div>
        <div className="form-field-in" style={{ animationDelay: "0.22s" }}>
          <Field label="Description (optional)"><Textarea value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        </div>
        <Button type="submit" disabled={create.isPending} className={!create.isPending ? "btn-glow" : ""}>
          {create.isPending ? "Saving…" : "Save expense"}
        </Button>
      </form>
    </Modal>
  );
}
