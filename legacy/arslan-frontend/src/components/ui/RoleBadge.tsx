import type { Role } from "@/lib/auth-store";
import { ROLE_COLORS, ROLE_LABELS } from "@/lib/role-color";

export function RoleBadge({ role }: { role: Role }) {
  const color = ROLE_COLORS[role];
  return (
    <span className="category-badge" style={{ background: `${color}26`, color, borderColor: `${color}55` }}>
      {ROLE_LABELS[role]}
    </span>
  );
}
