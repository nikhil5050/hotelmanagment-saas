"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, ChefHat, Flame, PackageCheck, QrCode, Utensils } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Button, Empty, ErrorState, PageHeader, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useMe } from "@/hooks/use-me";
import { useSettings } from "@/hooks/use-settings";
import Link from "next/link";
import type { KitchenStatus, KitchenTicket } from "@/types";

type Stage = KitchenTicket["stage"];
const columns: { key: Stage; title: string; bar: string; head: string; next?: { status: "preparing" | "ready" | "served"; label: string; icon: React.ComponentType<{ className?: string }> } }[] = [
  { key: "new", title: "New orders", bar: "bg-rose-500", head: "bg-rose-50 text-rose-800", next: { status: "preparing", label: "Start preparing", icon: Flame } },
  { key: "preparing", title: "Preparing", bar: "bg-amber-500", head: "bg-amber-50 text-amber-800", next: { status: "ready", label: "Mark all ready", icon: CheckCheck } },
  { key: "ready", title: "Ready to serve", bar: "bg-emerald-500", head: "bg-emerald-50 text-emerald-800", next: { status: "served", label: "Served / handed over", icon: Utensils } },
];
const dot: Record<KitchenStatus, string> = { pending: "bg-rose-500", preparing: "bg-amber-500", ready: "bg-emerald-500", served: "bg-sky-500" };
const itemNext: Partial<Record<KitchenStatus, KitchenStatus>> = { pending: "preparing", preparing: "ready", ready: "served" };

function age(iso: string, now: number) {
  const m = Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60000));
  return { text: m < 1 ? "just now" : m < 60 ? `${m} min` : `${Math.floor(m / 60)}h ${m % 60}m`, late: m >= 20 };
}

export default function Kitchen() {
  const { kitchenOn, isLoading } = useSettings();
  if (!isLoading && !kitchenOn) return <><PageHeader title="Kitchen" /><Empty title="Kitchen screen is turned off" hint="Enable it in Settings → Billing & receipts → “Use kitchen display screen”." /><p className="mt-3 text-center text-sm"><Link className="text-brand-700 underline" href="/settings">Open settings</Link></p></>;
  return <KitchenBoard />;
}

function KitchenBoard() {
  const qc = useQueryClient();
  const me = useMe();
  const canWrite = me.data?.subscription_allows_write !== false;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t); }, []);

  const q = useQuery({ queryKey: ["kitchen", "tickets"], queryFn: () => api<KitchenTicket[]>("/kitchen/tickets"), refetchInterval: 5_000 });
  const done = () => { qc.invalidateQueries({ queryKey: ["kitchen"] }); qc.invalidateQueries({ queryKey: ["order"] }); };
  const ticket = useMutation({ mutationFn: (v: { id: string; status: string }) => api(`/kitchen/orders/${v.id}/status`, { body: { status: v.status } }), onSuccess: done, onError: (e: any) => toast.error(e.message) });
  const item = useMutation({ mutationFn: (v: { id: string; status: KitchenStatus }) => api(`/kitchen/items/${v.id}`, { method: "PATCH", body: { status: v.status } }), onSuccess: done, onError: (e: any) => toast.error(e.message) });

  // beep when a brand-new ticket appears (not on first load)
  const seen = useRef<Set<string> | null>(null);
  useEffect(() => {
    if (!q.data) return;
    const ids = new Set(q.data.filter((t) => t.stage === "new").map((t) => t.order_id));
    if (seen.current && [...ids].some((id) => !seen.current!.has(id))) {
      toast.info("New order for the kitchen");
      try { const c = new AudioContext(); const o = c.createOscillator(); o.connect(c.destination); o.frequency.value = 880; o.start(); o.stop(c.currentTime + 0.15); } catch { /* audio blocked until the user interacts */ }
    }
    seen.current = ids;
  }, [q.data]);

  return (
    <>
      <PageHeader title="Kitchen" description="Live orders from every table and parcel. Updates automatically." actions={<span className="flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1.5 text-sm text-slate-600"><ChefHat className="h-4 w-4" />{q.data?.length ?? 0} open</span>} />
      {q.isLoading ? <div className="grid gap-4 lg:grid-cols-3">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-64" />)}</div>
        : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} />
        : !q.data?.length ? <Empty title="Kitchen is clear" hint="New orders from the Tables and Orders pages show up here instantly." />
        : <div className="grid items-start gap-4 lg:grid-cols-3">
          {columns.map((col) => {
            const list = q.data.filter((t) => t.stage === col.key);
            return (
              <section key={col.key} aria-label={col.title} className="min-w-0 rounded-2xl bg-slate-100/70 p-2.5">
                <h2 className={cn("mb-2.5 flex items-center justify-between rounded-xl px-3 py-2 text-sm font-bold", col.head)}>{col.title}<span className="rounded-full bg-white/70 px-2 text-xs tabular-nums">{list.length}</span></h2>
                <div className="space-y-3">
                  {!list.length && <p className="py-6 text-center text-sm text-slate-400">Nothing here</p>}
                  {list.map((t) => { const a = age(t.created_at, now); const parcel = t.order_type === "parcel"; return (
                    <article key={t.order_id} className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                      <div className={cn("h-1.5", col.bar)} />
                      <div className="p-3">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5 text-lg font-bold leading-tight">{parcel ? <><PackageCheck className="h-5 w-5 shrink-0 text-violet-600" />Parcel {t.token}</> : <>Table {t.table_number}</>}{t.source === "qr" && <span title="Ordered by the guest from the table QR code" className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-2 py-0.5 text-xs font-semibold text-sky-800"><QrCode className="h-3.5 w-3.5" />QR</span>}</div>
                            <div className="truncate text-xs text-slate-500">Order #{t.order_number}{(parcel || t.source === "qr") && t.customer_name ? ` · ${t.customer_name}` : ""}</div>
                          </div>
                          <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums", a.late ? "bg-red-100 text-red-700" : "bg-slate-100 text-slate-600")}>{a.text}</span>
                        </div>
                        <ul className="mt-2.5 divide-y divide-slate-100 text-sm">
                          {t.items.map((i) => { const nx = itemNext[i.kitchen_status]; return (
                            <li key={i.id} className="flex items-start gap-2 py-1.5">
                              <span className={cn("mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full", dot[i.kitchen_status])} aria-label={i.kitchen_status} />
                              <div className="min-w-0 flex-1"><span className="font-bold tabular-nums">{i.quantity}×</span> <span className="font-medium">{i.product_name}</span>{i.notes && <div className="mt-0.5 rounded bg-amber-50 px-1.5 py-0.5 text-xs font-medium text-amber-800">📝 {i.notes}</div>}</div>
                              {nx && canWrite && <button onClick={() => item.mutate({ id: i.id, status: nx })} disabled={item.isPending} className="shrink-0 rounded-md border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50" aria-label={`Mark ${i.product_name} ${nx}`}>{nx === "preparing" ? "Start" : nx === "ready" ? "Ready" : "Served"}</button>}
                            </li>); })}
                        </ul>
                        {col.next && canWrite && <Button className="mt-2.5 w-full" size="lg" loading={ticket.isPending && ticket.variables?.id === t.order_id} onClick={() => ticket.mutate({ id: t.order_id, status: col.next!.status })}><col.next.icon className="h-5 w-5" />{col.next.label}</Button>}
                      </div>
                    </article>); })}
                </div>
              </section>);
          })}
        </div>}
    </>
  );
}
