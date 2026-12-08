import React, { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  CloudRain,
  FileBarChart2,
  Home,
  Languages,
  Menu,
  Moon,
  Scale,
  Sprout,
  Sun,
  Tag,
  TrendingUp,
  Warehouse,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/primitives";
import { useLanguage } from "@/context/LanguageContext";
import { useTheme } from "@/context/ThemeContext";

export function Layout({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { lang, setLang, t } = useLanguage();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  const workspaceNav = [
    { to: "/", label: t.nav.home, icon: Home },
    { to: "/explorer", label: t.nav.marketPrice, icon: Tag },
    { to: "/forecast", label: t.nav.forecast, icon: TrendingUp },
    { to: "/compare", label: t.nav.bestMandi, icon: Scale },
    { to: "/advisory", label: t.nav.advisory, icon: Sprout },
  ];

  const domainNav = [
    { to: "/crops", label: t.nav.cropStorage, icon: Warehouse },
    { to: "/weather", label: t.nav.weather, icon: CloudRain },
    { to: "/reports", label: t.nav.reports, icon: FileBarChart2 },
  ];

  const allNav = [...workspaceNav, ...domainNav];
  const currentNav = allNav.find((n) => (n.to === "/" ? location.pathname === "/" : location.pathname.startsWith(n.to)));

  const mobileQuickItems = [
    { to: "/", label: lang === "te" ? "హోమ్" : "Home", icon: Home },
    { to: "/explorer", label: lang === "te" ? "ధరలు" : "Prices", icon: Tag },
    { to: "/compare", label: lang === "te" ? "ఉత్తమ మండి" : "Best Mandi", icon: Scale },
    { to: "/advisory", label: lang === "te" ? "సలహా" : "Sell/Wait", icon: Sprout },
  ];

  const languageSwitch = (
    <div
      className="inline-flex items-center rounded-lg border border-border bg-muted p-0.5"
      role="group"
      aria-label="Language switcher"
    >
      <button
        type="button"
        onClick={() => setLang("en")}
        className={cn(
          "min-h-[30px] rounded-md px-2.5 text-xs font-semibold transition-all",
          lang === "en"
            ? "bg-card text-primary shadow-sm border border-border/80"
            : "text-muted-foreground hover:text-foreground"
        )}
      >
        English
      </button>
      <button
        type="button"
        onClick={() => setLang("te")}
        className={cn(
          "min-h-[30px] rounded-md px-2.5 text-xs font-semibold transition-all",
          lang === "te"
            ? "bg-card text-primary shadow-sm border border-border/80"
            : "text-muted-foreground hover:text-foreground"
        )}
      >
        తెలుగు
      </button>
    </div>
  );

  const themeButton = (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      title={theme === "dark" ? "Light mode" : "Dark mode"}
      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-border bg-muted text-muted-foreground hover:text-foreground hover:border-primary/40 transition-colors"
    >
      {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  );

  const renderNavLink = (item: { to: string; label: string; icon: React.ComponentType<{ className?: string }> }) => {
    const Icon = item.icon;
    return (
      <NavLink
        key={item.to}
        to={item.to}
        end={item.to === "/"}
        onClick={() => setMobileOpen(false)}
        className={({ isActive }) =>
          cn(
            "group flex items-center gap-2.5 rounded-lg px-3 min-h-[40px] py-2 text-[13px] font-medium transition-all border",
            isActive
              ? "bg-sidebar-accent text-sidebar-accent-foreground border-primary/35 shadow-[0_0_20px_-10px_var(--primary)] font-semibold"
              : "border-transparent text-sidebar-foreground/80 hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground"
          )
        }
      >
        {({ isActive }) => (
          <>
            <Icon
              className={cn(
                "h-4 w-4 shrink-0 transition-colors",
                isActive ? "text-primary" : "text-muted-foreground group-hover:text-foreground"
              )}
            />
            <span className="truncate">{item.label}</span>
          </>
        )}
      </NavLink>
    );
  };

  const navContent = (
    <div className="flex flex-col h-full bg-sidebar text-sidebar-foreground">
      {/* Brand Header */}
      <div className="px-4 py-4 border-b border-sidebar-border">
        <div className="flex items-center gap-3">
          <div
            className="flex h-9 w-9 items-center justify-center rounded-lg text-primary-foreground shadow-sm shrink-0"
            style={{ background: "var(--gradient-primary)" }}
          >
            <Sprout className="h-4.5 w-4.5" />
          </div>
          <div className="min-w-0">
            <div className="font-display text-sm font-bold tracking-tight text-foreground truncate">
              {t.brandName}
            </div>
            <div className="text-[11px] font-medium text-muted-foreground truncate">{t.brandTagline}</div>
          </div>
        </div>
        <div className="mt-3 flex items-center justify-between gap-2">
          <Badge variant="default" className="font-mono text-[10px]">
            v1.0 · PS-19
          </Badge>
          <span className="font-mono text-[10px] text-muted-foreground">AIHack 2026</span>
        </div>
      </div>

      {/* Grouped Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-5 overflow-y-auto" aria-label="Main Navigation">
        <div className="space-y-1">
          <div className="px-3 pb-1 eyebrow">Workspace</div>
          {workspaceNav.map(renderNavLink)}
        </div>

        <div className="space-y-1">
          <div className="px-3 pb-1 eyebrow">Intelligence &amp; Data</div>
          {domainNav.map(renderNavLink)}
        </div>
      </nav>

      {/* Sidebar Footer */}
      <div className="p-3.5 border-t border-sidebar-border bg-background/40 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
            <Languages className="h-3.5 w-3.5 text-primary" /> Language
          </span>
          {languageSwitch}
        </div>
        <p className="text-[11px] leading-relaxed text-muted-foreground">{t.disclaimer}</p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-background text-foreground">
      {/* Mobile Header */}
      <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between bg-sidebar/90 backdrop-blur-md border-b border-border px-4 py-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div
            className="flex h-8 w-8 items-center justify-center rounded-lg text-primary-foreground shrink-0"
            style={{ background: "var(--gradient-primary)" }}
          >
            <Sprout className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="font-display font-bold text-sm text-foreground truncate">{t.brandName}</div>
            <div className="text-[11px] text-muted-foreground truncate">{t.brandTagline}</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {themeButton}
          {languageSwitch}
          <button
            type="button"
            aria-label="Toggle navigation menu"
            onClick={() => setMobileOpen((v) => !v)}
            className="min-h-[38px] min-w-[38px] flex items-center justify-center rounded-lg border border-border bg-muted text-foreground hover:bg-secondary"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-40 flex">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-xs" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-50 w-72 max-w-[86vw] bg-sidebar border-r border-sidebar-border h-full shadow-2xl">
            {navContent}
          </aside>
        </div>
      )}

      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 bg-sidebar border-r border-sidebar-border sticky top-0 h-screen">
        {navContent}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Desktop Topbar */}
        <header className="hidden lg:flex sticky top-0 z-20 h-14 items-center justify-between border-b border-border bg-background/80 backdrop-blur-md px-8">
          <div className="flex items-center gap-2.5 text-xs">
            <span className="text-muted-foreground font-medium">{t.brandName}</span>
            <span className="text-border">/</span>
            <span className="font-display font-semibold text-foreground">{currentNav?.label || t.nav.home}</span>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-[11px] font-mono text-muted-foreground">
              <span className="h-1.5 w-1.5 rounded-full bg-primary" />
              Agri-Forecast &amp; Advisory
            </span>
            {themeButton}
          </div>
        </header>

        <main className="flex-1 min-w-0 pb-24 lg:pb-10">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-5 sm:py-7">{children}</div>
        </main>
      </div>

      {/* Mobile Quick Bottom Navigation */}
      <nav
        aria-label="Quick Mobile Navigation"
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-sidebar/95 backdrop-blur-md border-t border-border grid grid-cols-4 px-1 py-1.5"
      >
        {mobileQuickItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn(
                  "flex flex-col items-center justify-center gap-0.5 py-1.5 rounded-lg text-[11px] font-semibold transition-colors",
                  isActive ? "text-primary tone-primary" : "text-muted-foreground"
                )
              }
            >
              <Icon className="h-4 w-4" />
              <span className="truncate max-w-[76px]">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
