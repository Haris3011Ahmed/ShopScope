export const canvasOptions = [
  { id: "deep-ledger", name: "Deep Ledger", desc: "Near-flat, one breathing glow — the quiet signature look" },
  { id: "daybreak-grid", name: "Daybreak Grid", desc: "Soft dot-grid with a corner glow" },
  { id: "aurora-drift", name: "Aurora Drift", desc: "Slow drifting gradient blobs" },
  { id: "market-weave", name: "Market Weave", desc: "Diagonal crosshatch texture" },
  { id: "current-glass", name: "Current Glass", desc: "Frosted blobs with a passing light sweep" },
  { id: "paper-grain", name: "Paper Grain", desc: "Film grain over ruled lines" },
] as const;

export type CanvasId = (typeof canvasOptions)[number]["id"];

export const typeOptions = [
  { id: "grotesk-standard", name: "Grotesk Standard", desc: "Space Grotesk", font: '"Space Grotesk", sans-serif' },
  { id: "ledger-serif", name: "Ledger Serif", desc: "Fraunces", font: '"Fraunces", serif' },
  { id: "market-mono", name: "Market Mono", desc: "JetBrains Mono", font: '"JetBrains Mono", monospace' },
  { id: "signal-condensed", name: "Signal Condensed", desc: "Big Shoulders Display", font: '"Big Shoulders Display", sans-serif' },
] as const;

export type TypeId = (typeof typeOptions)[number]["id"];
