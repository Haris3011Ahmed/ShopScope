import { HTMLAttributes } from "react";

export function Badge({ variant, className = "", ...props }: HTMLAttributes<HTMLSpanElement> & { variant?: "accent" | "success" | "danger" }) {
  const v = variant === "accent" ? "badge-accent" : variant === "success" ? "badge-success" : variant === "danger" ? "badge-danger" : "";
  return <span className={`badge ${v} ${className}`} {...props} />;
}
