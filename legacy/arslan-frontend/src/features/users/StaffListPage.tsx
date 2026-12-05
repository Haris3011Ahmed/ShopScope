import { useState } from "react";
import { Users, Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/Table";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { RoleBadge } from "@/components/ui/RoleBadge";
import { StatusToggle } from "@/components/ui/StatusToggle";
import { CompositionBar } from "@/components/ui/CompositionBar";
import { Thumb } from "@/components/ui/Thumb";
import { WelcomeBurst } from "@/components/ui/WelcomeBurst";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { ROLE_COLORS, ROLE_LABELS } from "@/lib/role-color";
import { useApiGet, useApiMutation } from "@/lib/use-api";
import { usersApi, type StaffUser } from "./api";
import { StaffForm } from "./StaffForm";
import { TeamIllustration } from "./TeamIllustration";

export function StaffListPage() {
  const { data: staff, loading, refetch } = useApiGet(() => usersApi.list(), []);
  const [editing, setEditing] = useState<StaffUser | null>(null);
  const [creating, setCreating] = useState(false);
  const [welcomeName, setWelcomeName] = useState<string | null>(null);
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });

  function handleDone(createdName?: string) {
    setCreating(false);
    setEditing(null);
    refetch();
    if (createdName) setWelcomeName(createdName);
  }

  const activeCount = staff?.filter((s) => s.is_active).length ?? 0;
  const roleOrder: StaffUser["role"][] = ["owner", "cashier", "stock_keeper"];
  const roleSegments = roleOrder.map((role) => ({
    label: ROLE_LABELS[role],
    value: staff?.filter((s) => s.role === role).length ?? 0,
    color: ROLE_COLORS[role],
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
        <div className="ghost-text">TEAM</div>

        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Active Team Members</div>
          <h1 className="hero-number tabular" style={{ fontSize: "clamp(48px, 6vw, 86px)", margin: "14px 0 10px" }}>
            <AnimatedNumber text={String(activeCount)} />
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.9s" }}>
            Out of {staff?.length ?? 0} total staff accounts on record
          </p>

          <div className="ticker-row soft-in" style={{ animationDelay: "1.1s" }}>
            <div className="ticker-item"><span className="ticker-label">Owners</span><span className="ticker-value tabular">{roleSegments[0].value}</span></div>
            <div className="ticker-item"><span className="ticker-label">Cashiers</span><span className="ticker-value tabular">{roleSegments[1].value}</span></div>
            <div className="ticker-item"><span className="ticker-label">Stock Keepers</span><span className="ticker-value tabular">{roleSegments[2].value}</span></div>
          </div>

          <div className="form-field-in" style={{ animationDelay: "1.3s", marginTop: 20, maxWidth: 420 }}>
            <CompositionBar segments={roleSegments} />
          </div>
        </div>

        <div className="dash-illustration"><TeamIllustration /></div>
      </div>

      <div className="page-header" style={{ marginTop: 12 }}>
        <h2 style={{ fontSize: 18, fontWeight: 600 }}>Staff accounts</h2>
        <Button onClick={() => setCreating(true)} className="btn-glow"><Plus size={16} /> Add staff</Button>
      </div>

      {loading ? (
        <div className="stack">{Array.from({ length: 3 }).map((_, i) => <div key={i} className="skeleton-row" />)}</div>
      ) : !staff?.length ? (
        <EmptyState title="No staff accounts yet" desc="Add a cashier or stock keeper to get started." icon={<Users size={22} />} />
      ) : (
        <Table>
          <THead><TR><TH>Name</TH><TH>Username</TH><TH>Role</TH><TH>Status</TH><TH /></TR></THead>
          <TBody>
            {staff.map((s, i) => <StaffRow key={s.id} staff={s} index={i} onEdit={() => setEditing(s)} onChanged={refetch} />)}
          </TBody>
        </Table>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="Add staff account">
        <StaffForm onDone={handleDone} />
      </Modal>
      <Modal open={!!editing} onClose={() => setEditing(null)} title="Edit staff account">
        {editing && <StaffForm staff={editing} onDone={handleDone} />}
      </Modal>

      {welcomeName && <WelcomeBurst name={welcomeName} onDone={() => setWelcomeName(null)} />}
    </div>
  );
}

function StaffRow({ staff, index, onEdit, onChanged }: { staff: StaffUser; index: number; onEdit: () => void; onChanged: () => void }) {
  const toggleActive = useApiMutation((isActive: boolean) => usersApi.update(staff.id, { is_active: isActive }));

  async function handleToggle() {
    const res = await toggleActive.mutate(!staff.is_active);
    if (res) onChanged();
  }

  return (
    <TR className="t-row-in-left" style={{ animationDelay: `${index * 0.05}s` }}>
      <TD>
        <div className="cat-name-cell"><Thumb name={staff.full_name} size={32} /><span>{staff.full_name}</span></div>
      </TD>
      <TD className="muted">{staff.username}</TD>
      <TD><RoleBadge role={staff.role} /></TD>
      <TD><StatusToggle active={staff.is_active} onToggle={handleToggle} pending={toggleActive.isPending} /></TD>
      <TD><Button size="sm" variant="outline" onClick={onEdit}>Edit</Button></TD>
    </TR>
  );
}
