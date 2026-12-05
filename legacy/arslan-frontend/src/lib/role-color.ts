import type { Role } from "./auth-store";

/** Fixed per-role colors, intentionally theme-independent — a role's
 *  identity color should stay recognizable no matter which canvas/mode
 *  the viewer has chosen, same rationale as the semantic success/danger
 *  tokens. */
export const ROLE_COLORS: Record<Role, string> = {
  owner: "#d4a853",
  cashier: "#3b82f6",
  stock_keeper: "#3f8f5c",
};

export const ROLE_LABELS: Record<Role, string> = {
  owner: "Owner",
  cashier: "Cashier",
  stock_keeper: "Stock Keeper",
};
