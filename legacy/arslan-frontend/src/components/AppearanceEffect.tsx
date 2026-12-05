import { useEffect } from "react";
import { useAppearanceStore } from "@/lib/appearance-store";

/** Applies the three independent appearance attributes to <html>. */
export function AppearanceEffect() {
  const { mode, canvas, typography, animationsEnabled } = useAppearanceStore();

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute("data-mode", mode);
    root.setAttribute("data-canvas", canvas);
    root.setAttribute("data-type", typography);
    root.setAttribute("data-animations", animationsEnabled ? "on" : "off");
  }, [mode, canvas, typography, animationsEnabled]);

  return null;
}
