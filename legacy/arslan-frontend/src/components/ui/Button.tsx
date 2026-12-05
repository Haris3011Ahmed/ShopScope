import { ButtonHTMLAttributes, forwardRef } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "outline" | "ghost" | "danger" | "icon";
  size?: "sm" | "default" | "lg";
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ variant = "default", size = "default", className = "", ...props }, ref) => {
    const variantClass =
      variant === "outline" ? "btn-outline" :
      variant === "ghost" ? "btn-ghost" :
      variant === "danger" ? "btn-danger" :
      variant === "icon" ? "btn-icon" : "";
    const sizeClass = size === "sm" ? "btn-sm" : size === "lg" ? "btn-lg" : "";
    return <button ref={ref} className={`btn ${variantClass} ${sizeClass} ${className}`} {...props} />;
  }
);
Button.displayName = "Button";
