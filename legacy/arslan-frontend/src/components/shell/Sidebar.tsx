import { NavLink } from "react-router-dom";
import {
  LayoutGrid, ShoppingCart, Undo2, Boxes, PackagePlus, Receipt,
  Users, BarChart3, Palette, Sparkles, MessageSquareText, ChevronsLeft, ChevronsRight, Database,
} from "lucide-react";
import { useAuthStore, type Role } from "@/lib/auth-store";
import { useUiStore } from "@/lib/ui-store";

interface NavItem { label: string; to: string; icon: typeof LayoutGrid; roles: Role[]; }

const NAV_ITEMS: NavItem[] = [
  { label: "Import Data", to: "/import", icon: Database, roles: ["owner"] },
  { label: "POS", to: "/pos", icon: ShoppingCart, roles: ["cashier", "owner"] },
  { label: "Returns", to: "/returns", icon: Undo2, roles: ["cashier", "owner"] },
  { label: "Catalog", to: "/inventory", icon: Boxes, roles: ["stock_keeper", "owner"] },
  { label: "Purchases", to: "/purchases", icon: PackagePlus, roles: ["stock_keeper", "owner"] },
  { label: "Expenses", to: "/expenses", icon: Receipt, roles: ["owner"] },
  { label: "Staff", to: "/staff", icon: Users, roles: ["owner"] },
  { label: "Analytics", to: "/analytics", icon: BarChart3, roles: ["owner"] },
  { label: "AI Insights", to: "/projections", icon: Sparkles, roles: ["owner"] },
  { label: "Ask ShopScope", to: "/ask", icon: MessageSquareText, roles: ["owner"] },
  { label: "Appearance", to: "/appearance", icon: Palette, roles: ["owner", "cashier", "stock_keeper"] },
];

export function Sidebar() {
  const role = useAuthStore((s) => s.user?.role);
  const { sidebarCollapsed, toggleSidebar } = useUiStore();
  const visible = NAV_ITEMS.filter((i) => !role || i.roles.includes(role));

  return (
    <aside className={`sidebar ${sidebarCollapsed ? "collapsed" : ""}`}>
      <div className="sidebar-brand">
        <img className="sidebar-brand-logo" src="/shopscope-logo.svg" alt="" />
        <span>ShopScope</span>
        <span className="sidebar-brand-ai">AI</span>
      </div>
      <nav className="sidebar-nav">
        {visible.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              title={item.label}
              className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
            >
              <Icon size={18} />
              <span className="nav-label">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
      <div className="sidebar-footer">
        <button className="collapse-btn" onClick={toggleSidebar} title={sidebarCollapsed ? "Expand" : "Collapse"}>
          {sidebarCollapsed ? <ChevronsRight size={18} /> : <ChevronsLeft size={18} />}
        </button>
      </div>
    </aside>
  );
}
