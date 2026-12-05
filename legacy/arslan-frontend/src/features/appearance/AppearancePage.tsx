import { Sun, Moon, Sparkles } from "lucide-react";
import { canvasOptions, typeOptions } from "@/lib/appearance-options";
import { useAppearanceStore } from "@/lib/appearance-store";
import { CanvasPreview } from "@/components/CanvasLayer";

export function AppearancePage() {
  const { mode, canvas, canvasBrightness, typography, animationsEnabled, setMode, setCanvas, setCanvasBrightness, setAnimationsEnabled, setTypography } = useAppearanceStore();

  return (
    <div>
      <h1 className="font-display" style={{ fontSize: 30, fontWeight: 700, marginBottom: 6 }}>Appearance</h1>
      <p style={{ color: "var(--text-muted)", marginBottom: 36 }}>
        Canvas, typography, and base mode are independent — mix any combination.
      </p>

      <section className="appearance-section">
        <h3>Base mode</h3>
        <p className="sub">Controls surface and text lightness only.</p>
        <div className="mode-toggle">
          <button className={`mode-option ${mode === "light" ? "selected" : ""}`} onClick={() => setMode("light")}>
            <Sun size={18} /> Light
          </button>
          <button className={`mode-option ${mode === "dark" ? "selected" : ""}`} onClick={() => setMode("dark")}>
            <Moon size={18} /> Dark
          </button>
        </div>
      </section>

      <section className="appearance-section">
        <h3>Motion</h3>
        <p className="sub">Show or skip the page opening sweep. Other interface and canvas animations remain active.</p>
        <button
          type="button"
          className={`motion-toggle ${animationsEnabled ? "enabled" : ""}`}
          role="switch"
          aria-checked={animationsEnabled}
          onClick={() => setAnimationsEnabled(!animationsEnabled)}
        >
          <span className="motion-toggle-icon"><Sparkles size={17} /></span>
          <span className="motion-toggle-copy"><strong>Page opening animation</strong><small>{animationsEnabled ? "Opening sweep is on" : "Opening sweep is off"}</small></span>
          <span className="motion-toggle-track" aria-hidden="true"><span /></span>
        </button>
      </section>

      <section className="appearance-section">
        <h3>Canvas</h3>
        <p className="sub">Choose the background atmosphere running behind every page.</p>
        <div className="canvas-grid">
          {canvasOptions.map((c) => (
            <button key={c.id} className={`canvas-card ${canvas === c.id ? "selected" : ""}`} onClick={() => setCanvas(c.id)}>
              <div className="canvas-preview"><CanvasPreview canvasId={c.id} brightness={canvasBrightness} /></div>
              <div className="canvas-card-body">
                <div className="name">{c.name}</div>
                <div className="desc">{c.desc}</div>
              </div>
            </button>
          ))}
        </div>
        <div className="canvas-brightness">
          <div className="canvas-brightness-heading">
            <label htmlFor="canvas-brightness">Canvas brightness</label>
            <output htmlFor="canvas-brightness">{Math.round(canvasBrightness * 100)}%</output>
          </div>
          <input
            id="canvas-brightness"
            className="canvas-brightness-slider"
            type="range"
            min="0.8"
            max="1.4"
            step="0.01"
            value={canvasBrightness}
            onChange={(event) => setCanvasBrightness(Number(event.target.value))}
            aria-label="Canvas brightness"
          />
          <div className="canvas-brightness-scale"><span>Subtle</span><span>Vivid</span></div>
        </div>
      </section>

      <section className="appearance-section">
        <h3>Typography</h3>
        <p className="sub">Display + body font pairing used across the app.</p>
        <div className="type-grid">
          {typeOptions.map((t) => (
            <button key={t.id} className={`type-card ${typography === t.id ? "selected" : ""}`} onClick={() => setTypography(t.id)}>
              <div className="aa" style={{ fontFamily: t.font }}>Aa</div>
              <div className="name">{t.name}</div>
              <div className="desc">{t.desc}</div>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
