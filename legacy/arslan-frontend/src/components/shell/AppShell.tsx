import { Outlet, useNavigate } from "react-router-dom";
import { LogOut, Trash2 } from "lucide-react";
import { Sidebar } from "./Sidebar";
import { CanvasLayer } from "@/components/CanvasLayer";
import { useAuthStore } from "@/lib/auth-store";
import { api } from "@/lib/api";

export function AppShell() {
  const user = useAuthStore((s) => s.user);
  const clearSession = useAuthStore((s) => s.clearSession);
  const navigate = useNavigate();

  async function handleLogout() {
    try {
      await api.post("/auth/logout");
    } catch {
      // Tokens are stateless; clearing the local session still completes logout.
    } finally {
      clearSession();
      navigate("/login", { replace: true });
    }
  }

  async function handleDeleteAccount() {
    if (!window.confirm("Delete your account? Your account will be deactivated and your personal details removed. Transaction history will be retained.")) return;
    try {
      await api.delete("/auth/account");
      clearSession();
      navigate("/login", { replace: true });
    } catch {
      window.alert("Your account could not be deleted. Please try again.");
    }
  }

  return (
    <div className="app-shell">
      <CanvasLayer />
      <Sidebar />
      <div className="main-col">
        <header className="topbar">
          <span className="topbar-user">{user?.full_name} · {user?.role}</span>
          <button type="button" className="topbar-action" onClick={handleLogout}><LogOut size={16} /> Log out</button>
          <button type="button" className="topbar-action topbar-action-danger" onClick={handleDeleteAccount}><Trash2 size={16} /> Delete account</button>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
