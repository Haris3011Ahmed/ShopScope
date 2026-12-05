import { ReactNode } from "react";
import { AppearanceEffect } from "@/components/AppearanceEffect";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <>
      <AppearanceEffect />
      {children}
    </>
  );
}
