import React from "react";
import { AlertCircle, CalendarClock, Inbox, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { useLanguage } from "@/context/LanguageContext";

export function Card({
  className,
  interactive = false,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { interactive?: boolean }) {
  return (
    <div
      className={cn(
        "rounded-xl surface-card text-card-foreground",
        interactive && "hover-lift",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("px-5 pt-5 pb-3.5 border-b border-border/70", className)} {...props}>
      {children}
    </div>
  );
}

export function CardTitle({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("font-display text-base font-semibold text-foreground tracking-tight", className)}
      {...props}
    >
      {children}
    </h3>
  );
}

export function CardContent({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("p-5", className)} {...props}>
      {children}
    </div>
  );
}

type BadgeVariant = "default" | "success" | "warning" | "danger" | "neutral" | "info" | "accent";

export function Badge({
  variant = "default",
  className,
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: React.ReactNode;
}) {
  const styles: Record<BadgeVariant, string> = {
    default: "tone-primary text-primary",
    success: "tone-success text-success",
    warning: "tone-warning text-warning",
    danger: "tone-danger text-destructive",
    neutral: "bg-muted text-muted-foreground border-border",
    info: "tone-info text-info",
    accent: "tone-accent text-accent",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline" | "ghost";
  size?: "sm" | "md" | "lg";
}) {
  const variants = {
    primary:
      "bg-primary text-primary-foreground hover:brightness-105 shadow-[0_0_24px_-6px_var(--primary)] disabled:opacity-50",
    secondary: "bg-secondary text-secondary-foreground hover:bg-muted border border-border",
    outline: "bg-card/80 text-foreground border border-border hover:bg-muted",
    ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
  };
  const sizes = {
    sm: "min-h-[36px] px-3 text-xs",
    md: "min-h-[42px] px-4 text-sm",
    lg: "min-h-[46px] px-5 text-sm",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-all focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function SelectField({
  label,
  hint,
  required,
  value,
  onChange,
  options,
  id,
}: {
  label: string;
  hint?: string;
  required?: boolean;
  value: string;
  onChange: (val: string) => void;
  options: Array<{ value: string; label: string }>;
  id?: string;
}) {
  return (
    <label className="block space-y-1.5">
      <span className="flex items-center gap-1 text-xs font-semibold text-muted-foreground">
        <span>{label}</span>
        {required && (
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        )}
      </span>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full min-h-[42px] rounded-lg border border-border bg-input px-3 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-ring/30 transition-colors"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value} className="bg-popover text-popover-foreground">
            {o.label}
          </option>
        ))}
      </select>
      {hint && <span className="block text-[11px] text-muted-foreground leading-snug">{hint}</span>}
    </label>
  );
}

export function InputField({
  label,
  hint,
  required,
  errorText,
  type = "text",
  value,
  onChange,
  placeholder,
  min,
  max,
  step,
  id,
}: {
  label: string;
  hint?: string;
  required?: boolean;
  errorText?: string;
  type?: string;
  value: string | number;
  onChange: (val: string) => void;
  placeholder?: string;
  min?: number;
  max?: number;
  step?: number | string;
  id?: string;
}) {
  return (
    <label className="block space-y-1.5">
      <span className="flex items-center gap-1 text-xs font-semibold text-muted-foreground">
        <span>{label}</span>
        {required && (
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        )}
      </span>
      <input
        id={id}
        type={type}
        value={value}
        min={min}
        max={max}
        step={step}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={Boolean(errorText)}
        className={cn(
          "w-full min-h-[42px] rounded-lg border bg-input px-3 text-sm text-foreground placeholder:text-muted-foreground/70 focus:outline-none focus:ring-2 transition-colors",
          errorText
            ? "border-destructive focus:border-destructive focus:ring-destructive/30"
            : "border-border focus:border-primary focus:ring-ring/30"
        )}
      />
      {errorText ? (
        <span className="block text-xs font-medium text-destructive">{errorText}</span>
      ) : hint ? (
        <span className="block text-[11px] text-muted-foreground leading-snug">{hint}</span>
      ) : null}
    </label>
  );
}

export function AlertBanner({
  variant = "info",
  title,
  action,
  children,
  className,
}: {
  variant?: "info" | "warning" | "danger" | "success";
  title?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  const styles = {
    info: "tone-info text-foreground",
    warning: "tone-warning text-foreground",
    danger: "tone-danger text-foreground",
    success: "tone-success text-foreground",
  };
  const titleAccent = {
    info: "text-info",
    warning: "text-warning",
    danger: "text-destructive",
    success: "text-success",
  };
  return (
    <div
      role={variant === "danger" ? "alert" : "status"}
      className={cn(
        "rounded-xl border px-4 py-3.5 text-sm flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3",
        styles[variant],
        className
      )}
    >
      <div>
        {title && <p className={cn("font-display font-semibold mb-0.5 text-sm", titleAccent[variant])}>{title}</p>}
        <div className="text-xs sm:text-sm leading-relaxed text-foreground/90">{children}</div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function SourceBadge({ sourceType }: { sourceType?: string | null }) {
  const { t } = useLanguage();
  if (!sourceType) return <Badge variant="neutral">{t.sources.UNKNOWN}</Badge>;
  if (sourceType === "VERIFIED_SOURCE_DATA") {
    return <Badge variant="success">{t.sources.VERIFIED_SOURCE_DATA}</Badge>;
  }
  if (sourceType === "DOWNLOADED_SOURCE_DATA") {
    return <Badge variant="info">{t.sources.DOWNLOADED_SOURCE_DATA}</Badge>;
  }
  if (sourceType === "USER_UPLOADED_DATA") {
    return <Badge variant="info">{t.sources.USER_UPLOADED_DATA}</Badge>;
  }
  if (sourceType === "SIMULATED_DEMO_DATA") {
    return <Badge variant="warning">{t.sources.SIMULATED_DEMO_DATA}</Badge>;
  }
  return <Badge variant="neutral">{sourceType}</Badge>;
}

export function ConfidenceBadge({ level, showCode = true }: { level?: string; showCode?: boolean }) {
  const { t } = useLanguage();
  const safeLevel = (level || "UNAVAILABLE") as keyof typeof t.confidence;
  const label = t.confidence[safeLevel] || t.confidence.UNAVAILABLE;
  const variant: BadgeVariant =
    level === "HIGH" ? "success" : level === "MEDIUM" ? "warning" : level === "LOW" ? "danger" : "neutral";
  return (
    <Badge variant={variant}>
      {label}
      {showCode && level ? ` (${level})` : ""}
    </Badge>
  );
}

export function FreshnessBadge({ latestDate }: { latestDate?: string | null }) {
  const { t } = useLanguage();
  if (!latestDate) return null;
  const parsed = new Date(`${latestDate}T00:00:00Z`);
  const ageDays = Number.isNaN(parsed.getTime())
    ? null
    : Math.max(0, Math.round((Date.now() - parsed.getTime()) / (1000 * 60 * 60 * 24)));
  const stale = ageDays !== null && ageDays > 7;
  return (
    <Badge variant={stale ? "warning" : "neutral"}>
      <CalendarClock className="h-3.5 w-3.5" />
      <span className="font-mono text-[11px]">
        {t.common.lastUpdated}: {latestDate}
        {stale ? ` (${ageDays}d old)` : ""}
      </span>
    </Badge>
  );
}

export function LoadingState({ message }: { message?: string }) {
  const { t } = useLanguage();
  return (
    <div
      className="rounded-xl surface-card p-8 text-center space-y-3.5"
      role="status"
      aria-busy="true"
    >
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full tone-primary border text-primary">
        <RefreshCw className="h-5 w-5 animate-spin" />
      </div>
      <p className="text-sm font-semibold text-foreground">{message || t.common.loading}</p>
      <div className="mx-auto max-w-md space-y-2 pt-1">
        <div className="h-3 rounded-md skeleton-shimmer" />
        <div className="h-3 w-3/4 mx-auto rounded-md skeleton-shimmer" />
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon = "inbox",
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: "inbox" | "alert";
}) {
  return (
    <div className="rounded-xl border border-dashed border-border bg-card/60 p-8 text-center space-y-3">
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-muted text-muted-foreground border border-border">
        {icon === "alert" ? <AlertCircle className="h-5 w-5 text-warning" /> : <Inbox className="h-5 w-5" />}
      </div>
      <h4 className="font-display text-base font-semibold text-foreground">{title}</h4>
      <p className="mx-auto max-w-lg text-xs sm:text-sm text-muted-foreground leading-relaxed">{description}</p>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}
