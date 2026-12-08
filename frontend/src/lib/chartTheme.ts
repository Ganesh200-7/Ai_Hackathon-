import type { CSSProperties } from "react";
import type { ThemeMode } from "@/context/ThemeContext";

export function getChartPalette(theme: ThemeMode) {
  const isLight = theme === "light";
  return {
    primary: isLight ? "#15803d" : "#4ade80", // Mint/Emerald (--chart-1)
    primaryFill: isLight ? "#16a34a" : "#4ade80",
    accent: isLight ? "#7c3aed" : "#a78bfa", // Violet (--chart-2)
    warning: isLight ? "#d97706" : "#fbbf24", // Amber (--chart-3)
    info: isLight ? "#0284c7" : "#38bdf8", // Sky (--chart-4)
    rose: isLight ? "#e11d48" : "#fb7185", // Rose (--chart-5)
    mutedBar: isLight ? "#cbd5e1" : "#3f4354",
    mutedLine: isLight ? "#64748b" : "#9ca3af",
    grid: isLight ? "#e2e8f0" : "#2b2e3b",
    axisText: isLight ? "#475569" : "#9da3b4",
    tooltipStyle: {
      backgroundColor: isLight ? "#ffffff" : "#181920",
      border: `1px solid ${isLight ? "#e2e8f0" : "#2f3342"}`,
      borderRadius: "0.75rem",
      color: isLight ? "#0f172a" : "#f4f5f8",
      fontSize: "12px",
      boxShadow: isLight
        ? "0 8px 24px -8px rgba(15, 23, 42, 0.14)"
        : "0 12px 32px -12px rgba(0, 0, 0, 0.75)",
    } satisfies CSSProperties,
    tooltipLabelStyle: {
      color: isLight ? "#334155" : "#cbd5e1",
      fontWeight: 600,
      marginBottom: "4px",
    } satisfies CSSProperties,
  };
}
