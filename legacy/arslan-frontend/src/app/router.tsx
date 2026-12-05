import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { ReactNode } from "react";
import { AppShell } from "@/components/shell/AppShell";
import { LoginPage } from "@/features/auth/LoginPage";
import { AppearancePage } from "@/features/appearance/AppearancePage";
import { useAuthStore, type Role } from "@/lib/auth-store";

import { StaffListPage } from "@/features/users/StaffListPage";
import { ProductListPage } from "@/features/inventory/ProductListPage";
import { PurchaseFormPage } from "@/features/purchases/PurchaseFormPage";
import { POSPage } from "@/features/sales/POSPage";
import { ReceiptView } from "@/features/sales/ReceiptView";
import { ReturnsPage } from "@/features/returns/ReturnsPage";
import { ExpenseLogPage } from "@/features/expenses/ExpenseLogPage";
import { DashboardPage } from "@/features/analytics/DashboardPage";
import { ProjectionsPage } from "@/features/ai/ProjectionsPage";
import { AskShopScopePage } from "@/features/ai/AskShopScopePage";
import { ImportDatabasePage } from "@/features/importer/ImportDatabasePage";

function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const user = useAuthStore((s) => s.user);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function DefaultRedirect() {
  const user = useAuthStore((s) => s.user);
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "cashier") return <Navigate to="/pos" replace />;
  if (user.role === "stock_keeper") return <Navigate to="/inventory" replace />;
  return <Navigate to="/analytics" replace />;
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<AppShell />}>
          <Route path="/" element={<DefaultRedirect />} />
          <Route path="/import" element={<RequireRole roles={["owner"]}><ImportDatabasePage /></RequireRole>} />
          <Route path="/pos" element={<RequireRole roles={["cashier", "owner"]}><POSPage /></RequireRole>} />
          <Route path="/sales/:id" element={<RequireRole roles={["cashier", "owner"]}><ReceiptView /></RequireRole>} />
          <Route path="/returns" element={<RequireRole roles={["cashier", "owner"]}><ReturnsPage /></RequireRole>} />
          <Route path="/inventory" element={<RequireRole roles={["stock_keeper", "owner"]}><ProductListPage /></RequireRole>} />
          <Route path="/purchases" element={<RequireRole roles={["stock_keeper", "owner"]}><PurchaseFormPage /></RequireRole>} />
          <Route path="/expenses" element={<RequireRole roles={["owner"]}><ExpenseLogPage /></RequireRole>} />
          <Route path="/staff" element={<RequireRole roles={["owner"]}><StaffListPage /></RequireRole>} />
          <Route path="/analytics" element={<RequireRole roles={["owner"]}><DashboardPage /></RequireRole>} />
          <Route path="/projections" element={<RequireRole roles={["owner"]}><ProjectionsPage /></RequireRole>} />
          <Route path="/ask" element={<RequireRole roles={["owner"]}><AskShopScopePage /></RequireRole>} />
          <Route path="/appearance" element={<AppearancePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
