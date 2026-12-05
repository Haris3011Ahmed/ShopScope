import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CanvasId, TypeId } from "./appearance-options";

interface AppearanceState {
  mode: "light" | "dark";
  canvas: CanvasId;
  canvasBrightness: number;
  animationsEnabled: boolean;
  typography: TypeId;
  setMode: (m: "light" | "dark") => void;
  setCanvas: (c: CanvasId) => void;
  setCanvasBrightness: (brightness: number) => void;
  setAnimationsEnabled: (enabled: boolean) => void;
  setTypography: (t: TypeId) => void;
}

export const useAppearanceStore = create<AppearanceState>()(
  persist(
    (set) => ({
      mode: "light",
      canvas: "current-glass",
      canvasBrightness: 1.12,
      animationsEnabled: true,
      typography: "grotesk-standard",
      setMode: (mode) => set({ mode }),
      setCanvas: (canvas) => set({ canvas }),
      setCanvasBrightness: (canvasBrightness) => set({ canvasBrightness }),
      setAnimationsEnabled: (animationsEnabled) => set({ animationsEnabled }),
      setTypography: (typography) => set({ typography }),
    }),
    { name: "shopscope2-appearance" }
  )
);
