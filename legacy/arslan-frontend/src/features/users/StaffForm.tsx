import { useState } from "react";
import { Field, Input, NativeSelect } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { useApiMutation } from "@/lib/use-api";
import type { Role } from "@/lib/auth-store";
import { usersApi, type StaffUser } from "./api";

const ROLE_OPTIONS = [
  { value: "cashier", label: "Cashier" },
  { value: "stock_keeper", label: "Stock Keeper" },
  { value: "owner", label: "Owner" },
];

export function StaffForm({ staff, onDone }: { staff?: StaffUser; onDone: (createdName?: string) => void }) {
  const isEdit = !!staff;
  const [username, setUsername] = useState(staff?.username ?? "");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState(staff?.full_name ?? "");
  const [role, setRole] = useState<Role>(staff?.role ?? "cashier");

  const create = useApiMutation(usersApi.create);
  const update = useApiMutation((data: Parameters<typeof usersApi.update>[1]) => usersApi.update(staff!.id, data));
  const pending = create.isPending || update.isPending;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (isEdit) {
      const res = await update.mutate({ full_name: fullName, role });
      if (res) onDone();
    } else {
      const res = await create.mutate({ username, password, full_name: fullName, role });
      if (res) onDone(fullName);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="stack">
      {!isEdit && (
        <div className="form-field-in" style={{ animationDelay: "0.04s" }}>
          <Field label="Username"><Input value={username} onChange={(e) => setUsername(e.target.value)} required /></Field>
        </div>
      )}
      <div className="form-field-in" style={{ animationDelay: "0.1s" }}>
        <Field label="Full name"><Input value={fullName} onChange={(e) => setFullName(e.target.value)} required /></Field>
      </div>
      {!isEdit && (
        <div className="form-field-in" style={{ animationDelay: "0.16s" }}>
          <Field label="Password"><Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></Field>
        </div>
      )}
      <div className="form-field-in" style={{ animationDelay: "0.22s" }}>
        <Field label="Role"><NativeSelect options={ROLE_OPTIONS} value={role} onChange={(e) => setRole(e.target.value as Role)} /></Field>
      </div>
      <Button type="submit" disabled={pending} className={!pending ? "btn-glow" : ""}>
        {pending ? "Saving…" : isEdit ? "Save changes" : "Create staff account"}
      </Button>
    </form>
  );
}
