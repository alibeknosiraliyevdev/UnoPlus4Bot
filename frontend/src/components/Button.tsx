import type { ButtonHTMLAttributes } from "react";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  kind?: "main" | "plain" | "light";
}

const KINDS = {
  main: "bg-red text-white",
  plain: "bg-panel text-text",
  light: "bg-white text-ink",
};

export function Button({ kind = "main", className = "", ...props }: Props) {
  return (
    <button
      type="button"
      className={`min-h-12 rounded-xl px-5 py-3 font-semibold transition-transform active:scale-[0.97] disabled:opacity-50 ${KINDS[kind]} ${className}`}
      {...props}
    />
  );
}
