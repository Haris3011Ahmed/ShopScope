import { useAppearanceStore } from "@/lib/appearance-store";

/** Full-page animated background. Mount once, fixed, behind all content. */
export function CanvasLayer() {
  const canvas = useAppearanceStore((s) => s.canvas);
  const canvasBrightness = useAppearanceStore((s) => s.canvasBrightness);
  return (
    <div className="canvas-surface" data-canvas={canvas} style={{ position: "fixed", filter: `brightness(${canvasBrightness})` }} aria-hidden>
      <div className="blob-a" />
      <div className="blob-b" />
      <div className="sweep" />
      <div className="grain" />
    </div>
  );
}

/** Small live preview used inside the Appearance page cards. */
export function CanvasPreview({ canvasId, brightness }: { canvasId: string; brightness?: number }) {
  return (
    <div className="canvas-surface" data-canvas={canvasId} style={brightness === undefined ? undefined : { filter: `brightness(${brightness})` }} aria-hidden>
      <div className="blob-a" />
      <div className="blob-b" />
      <div className="sweep" />
      <div className="grain" />
    </div>
  );
}
