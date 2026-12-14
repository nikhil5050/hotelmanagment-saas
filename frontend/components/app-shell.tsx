"use client";
import { useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, ChevronsLeft, ChevronsRight, LogOut, Menu as MenuIcon, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { logout, type Aud } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useMe } from "@/hooks/use-me";
import { useQrAlerts } from "@/hooks/use-qr-alerts";
import { Button, Skeleton } from "@/components/ui";

export type NavItem = { href: string; label: string; icon: React.ComponentType<{ className?: string }> };

export default function AppShell({ aud, nav, loginPath, brand, children }: { aud: Aud; nav: NavItem[]; loginPath: string; brand: string; children: React.ReactNode }) {
  const me = useMe(aud);
  const router = useRouter();
  const path = usePathname();
  const qc = useQueryClient();
  const [collapsed, setCollapsed] = useState(false);
  const [mobile, setMobile] = useState(false);
  const alerts = useQrAlerts(aud === "owner" && !!me.data && me.data.subscription_allows_write !== false);

  useEffect(() => { if (me.isError) router.replace(loginPath); }, [me.isError, router, loginPath]);
  useEffect(() => setMobile(false), [path]);

  if (me.isLoading || me.isError) return <div className="p-8"><Skeleton className="h-8 w-48" /><Skeleton className="mt-6 h-64 w-full" /></div>;
  const m = me.data!;
  const expired = aud === "owner" && m.subscription_allows_write === false;

  const doLogout = async () => { await logout(aud); qc.clear(); router.replace(loginPath); };
  const links = (compact: boolean) => nav.map((n) => {
    const active = path === n.href || path.startsWith(n.href + "/");
    return (
      <Link key={n.href} href={n.href} title={n.label} className={cn("flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium", active ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white")}>
        <n.icon className="h-5 w-5 shrink-0" />{!compact && n.label}
      </Link>
    );
  });

  return (
    <div className="flex min-h-screen">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col bg-slate-900 p-3 transition-[width] md:flex", collapsed ? "w-16" : "w-60")}>
        <div className="mb-4 flex items-center justify-between px-2 pt-1 text-white">
          {!collapsed && <span className="text-lg font-bold">{brand}</span>}
          <button onClick={() => setCollapsed(!collapsed)} aria-label="Toggle sidebar" className="rounded p-1 text-slate-400 hover:text-white">{collapsed ? <ChevronsRight className="h-5 w-5" /> : <ChevronsLeft className="h-5 w-5" />}</button>
        </div>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main">{links(collapsed)}</nav>
        <button onClick={doLogout} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-white"><LogOut className="h-5 w-5" />{!collapsed && "Sign out"}</button>
      </aside>

      {mobile && (
        <div className="fixed inset-0 z-40 md:hidden" onClick={() => setMobile(false)}>
          <div className="absolute inset-0 bg-slate-900/50" />
          <aside className="absolute left-0 top-0 flex h-full w-64 flex-col bg-slate-900 p-3" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-center justify-between px-2 text-white"><span className="text-lg font-bold">{brand}</span><button onClick={() => setMobile(false)} aria-label="Close menu"><X className="h-5 w-5" /></button></div>
            <nav className="flex flex-1 flex-col gap-1">{links(false)}</nav>
            <button onClick={doLogout} className="flex items-center gap-3 px-3 py-2 text-sm text-slate-400"><LogOut className="h-5 w-5" />Sign out</button>
          </aside>
        </div>
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-slate-200 bg-white px-4">
          <Button variant="ghost" size="icon" className="md:hidden" onClick={() => setMobile(true)} aria-label="Open menu"><MenuIcon className="h-5 w-5" /></Button>
          <div className="min-w-0 flex-1 truncate font-medium">{aud === "owner" ? m.restaurant_name : "Super Admin"}</div>
          {aud === "owner" && <button onClick={alerts.toggle} aria-pressed={alerts.soundOn} title={alerts.soundOn ? "QR order sound is ON (click to mute)" : "QR order sound is OFF (click to turn on)"} className={cn("flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm", alerts.soundOn ? "text-brand-700 hover:bg-brand-50" : "text-slate-400 hover:bg-slate-100")}>{alerts.soundOn ? <Bell className="h-4 w-4" /> : <BellOff className="h-4 w-4" />}<span className="hidden sm:inline">{alerts.soundOn ? "Sound on" : "Muted"}</span></button>}
          <div className="hidden text-sm text-slate-500 sm:block">{m.user.full_name}</div>
        </header>
        {expired && (
          <div role="status" className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900">
            {m.restaurant_active === false ? "This account is suspended." : `Your subscription is ${m.subscription_status}.`} New orders and billing are paused; your history stays available. <Link href="/subscription" className="font-semibold underline">Renewal instructions</Link>
          </div>
        )}
        <main className="mx-auto max-w-7xl p-4 pb-[calc(1rem+var(--hud,0px))] sm:p-6 sm:pb-[calc(1.5rem+var(--hud,0px))]">{children}</main>
      </div>
    </div>
  );
}
