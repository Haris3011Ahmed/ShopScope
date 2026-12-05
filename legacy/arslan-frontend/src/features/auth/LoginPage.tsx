import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Field, Input } from "@/components/ui/Field";
import { Button } from "@/components/ui/Button";
import { CanvasLayer } from "@/components/CanvasLayer";
import { useLogin } from "./api";
import { useAuthStore } from "@/lib/auth-store";
import { ArrowRight, BarChart3, CircleDollarSign, Package, ShieldCheck, Sparkles, TrendingUp } from "lucide-react";

export function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const navigate = useNavigate();
  const { mutate, isPending, error } = useLogin();
  const setSession = useAuthStore((s) => s.setSession);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const res = await mutate(username, password);
    if (res) navigate("/");
  }

  function handleGuestEntry() {
    setSession("mock-token", { id: 0, username: "guest", full_name: "Guest Demo", role: "owner" });
    navigate("/", { replace: true });
  }

  return (
    <div className="auth-screen">
      <CanvasLayer />
      <div className="auth-layout">
        <section className="auth-showcase" aria-label="ShopScope overview">
          <div className="auth-brand"><span className="auth-brand-mark"><BarChart3 size={19} strokeWidth={2.4} /></span><span>ShopScope</span></div>
          <div className="auth-showcase-copy">
            <span className="auth-kicker"><Sparkles size={14} /> YOUR BUSINESS, IN FOCUS</span>
            <h1>Make every<br /><span>move count.</span></h1>
            <p>One clear view of your inventory, sales, and the next opportunity waiting in your store.</p>
          </div>
          <div className="auth-preview" aria-hidden="true">
            <div className="auth-preview-head"><div><span className="auth-preview-label">STORE PULSE</span><strong>Today at a glance</strong></div><span className="auth-live"><i /> LIVE VIEW</span></div>
            <div className="auth-preview-stats">
              <div className="auth-preview-stat"><span><CircleDollarSign size={15} /> SALES</span><strong>In real time</strong><small><TrendingUp size={12} /> Always up to date</small></div>
              <div className="auth-preview-stat"><span><Package size={15} /> INVENTORY</span><strong>In your control</strong><small>Every item accounted for</small></div>
            </div>
            <div className="auth-chart"><div className="auth-chart-grid"><i /><i /><i /><i /></div><svg viewBox="0 0 520 100" preserveAspectRatio="none"><defs><linearGradient id="authChartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--accent)" stopOpacity=".3"/><stop offset="1" stopColor="var(--accent)" stopOpacity="0"/></linearGradient></defs><path className="auth-chart-area" d="M0 78 C40 68 52 82 92 58 S145 66 184 46 S242 60 280 31 S341 47 378 28 S434 42 470 15 S500 25 520 5 V100 H0Z"/><path className="auth-chart-line" d="M0 78 C40 68 52 82 92 58 S145 66 184 46 S242 60 280 31 S341 47 378 28 S434 42 470 15 S500 25 520 5"/></svg></div>
            <div className="auth-preview-foot"><span>YOUR STORE AT A GLANCE</span><span>BUILT FOR WHAT'S NEXT <ArrowRight size={12} /></span></div>
          </div>
          <div className="auth-showcase-foot"><span>CLARITY FOR EVERY CORNER OF YOUR BUSINESS</span><span>01 — 03</span></div>
        </section>
        <section className="auth-panel-wrap">
          <div className="auth-card">
            <div className="auth-mobile-brand"><span className="auth-brand-mark"><BarChart3 size={19} /></span><span>ShopScope</span></div>
            <div className="auth-wordmark">
              <span className="auth-kicker">WELCOME BACK</span>
              <h2 className="font-display">Your store awaits.</h2>
              <p>Sign in to pick up where you left off.</p>
            </div>
            <form className="auth-form" onSubmit={handleSubmit}>
              <Field label="Username">
                <Input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" placeholder="Enter your username" required />
              </Field>
              <Field label="Password">
                <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" placeholder="Enter your password" required />
              </Field>
              {error && <p className="auth-error">{error.response.data?.detail ?? "Invalid username or password."}</p>}
              <Button type="submit" size="lg" disabled={isPending}>{isPending ? "Signing in…" : <>Sign in <ArrowRight size={17} /></>}</Button>
            </form>
            <button className="auth-guest-button" type="button" onClick={handleGuestEntry}>Enter as guest</button>
            <div className="auth-secure"><ShieldCheck size={15} /><span>Your workspace is private and secure</span></div>
            <div className="auth-card-foot"><span>SHOP SCOPE</span><span>BUSINESS, IN BETTER FOCUS.</span></div>
          </div>
        </section>
      </div>
    </div>
  );
}
