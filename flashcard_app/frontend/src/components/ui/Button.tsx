import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-on-accent font-semibold",
  secondary: "bg-field text-ink font-medium",
  danger: "bg-danger-soft text-danger font-semibold",
  ghost: "text-accent font-medium",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

export function Button({ variant = "secondary", className = "", type, ...props }: ButtonProps) {
  return (
    <button
      type={type ?? "button"}
      className={`min-h-11 rounded-lg px-4 text-base disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  );
}
