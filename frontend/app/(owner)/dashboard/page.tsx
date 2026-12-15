"use client";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ChefHat, IndianRupee, PackageCheck, Receipt, ShoppingBag, Table2, TrendingUp } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import BarChart from "@/components/bar-chart";
import RangeFilter, { defaultRange, rangeParams } from "@/components/range-filter";
import { Card, CardBody, CardHeader, CardTitle, Empty, ErrorState, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { useMe } from "@/hooks/use-me";
import { cn, fmtDateTime, money } from "@/lib/utils";
import { useSettings } from "@/hooks/use-settings";
import type { KitchenTicket, OrderSummary, Page } from "@/types";

const rangeLabel: Record<string, string> = { today: "today", yesterday: "yesterday", last_7_days: "in the last 7 days", last_30_days: "in the last 30 days", this_month: "this month", custom: "in this period" };
const pay: Record<string, string> = { cash: "bg-emerald-500", upi: "bg-violet-500", card: "bg-sky-500" };

function Kpi({ icon: Icon, label, value, hint, tone, loading }: { icon: React.ComponentType<{ className?: string }>; label: string; value: React.ReactNode; hint?: string; tone: string; loading?: boolean }) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-3">
        <span className={cn("flex h-11 w-11 shrink-0 items-center justify-center rounded-xl", tone)}><Icon className="h-5 w-5" /></span>
        <div className="min-w-0">
          <p className="text-sm text-slate-500">{label}</p>
          {loading ? <Skeleton className="mt-1 h-7 w-24" /> : <p className="truncate text-2xl font-bold tabular-nums text-slate-900">{value}</p>}
        </div>
      </div>
      {hint && <p className="mt-2 text-xs text-slate-500">{hint}</p>}
    </Card>
  );
}

function Live({ href, icon: Icon, label, n, sub, tone, alert }: { href: string; icon: React.ComponentType<{ className?: string }>; label: string; n: number | undefined; sub: string; tone: string; alert?: boolean }) {
  return (
    <Link href={href} className={cn("group flex items-center gap-3 rounded-2xl border bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md", alert ? "border-rose-300" : "border-slate-200")}>
      <span className={cn("flex h-12 w-12 shrink-0 items-center justify-center rounded-xl", tone)}><Icon className="h-6 w-6" /></span>
      <div className="min-w-0 flex-1"><p className="text-3xl font-extrabold leading-none tabular-nums">{n ?? "–"}</p><p className="mt-1 truncate text-sm font-medium text-slate-700">{label}</p><p className="truncate text-xs text-slate-500">{sub}</p></div>
      <ArrowRight className="h-4 w-4 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-slate-600" />
    </Link>
  );
}

export default function Dashboard() {
  const me = useMe();
  const [range, setRange] = useState(defaultRange);
  const ready = range.preset !== "custom" || (range.from && range.to);
  const q = useQuery({ queryKey: ["dashboard", range], enabled: !!ready, queryFn: () => api<any>("/reports/dashboard", { params: rangeParams(range) }), refetchInterval: 30_000 });
  const kitchen = useQuery({ queryKey: ["kitchen", "tickets"], queryFn: () => api<KitchenTicket[]>("/kitchen/tickets"), refetchInterval: 10_000 });
  const d = q.data;
  const k = kitchen.data;
  const { kitchenOn } = useSettings();
  const parcels = useQuery({ queryKey: ["orders", "parcels"], queryFn: () => api<Page<OrderSummary>>("/orders", { params: { order_type: "parcel", active_only: true, page_size: 50 } }), refetchInterval: 10_000 });
  const occ = d?.table_occupancy;
  const total = Math.max(1, occ?.total ?? 0);
  const payTotal = (d?.payment_methods ?? []).reduce((s: number, p: any) => s + Number(p.total), 0) || 1;
  const topMax = Math.max(1, ...(d?.top_products ?? []).map((p: any) => p.quantity));
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{greet}{me.data?.user.full_name ? `, ${me.data.user.full_name.split(" ")[0]}` : ""} 👋</h1>
          <p className="text-sm text-slate-500">Here is how {me.data?.restaurant_name ?? "your restaurant"} is doing {rangeLabel[range.preset]}.</p>
        </div>
        <RangeFilter value={range} onChange={setRange} />
      </div>

      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : <>
        {/* what is happening right now */}
        <section aria-label="Right now">
          <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Right now</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Live href="/tables" icon={Table2} label="Tables in use" n={occ ? occ.occupied + occ.bill_pending : undefined} sub={occ ? `${occ.available} free of ${occ.total}` : ""} tone="bg-amber-100 text-amber-700" />
            {kitchenOn && <Live href="/kitchen" icon={ChefHat} label="Orders in kitchen" n={k?.filter((t) => t.stage !== "ready").length} sub={`${k?.filter((t) => t.stage === "new").length ?? 0} not started yet`} tone="bg-rose-100 text-rose-700" />}
            <Live href="/orders" icon={PackageCheck} label="Parcels open" n={parcels.data?.total} sub={kitchenOn ? `${k?.filter((t) => t.order_type === "parcel" && t.stage === "ready").length ?? 0} ready for pickup` : "waiting for pickup"} tone="bg-violet-100 text-violet-700" />
            <Live href="/tables" icon={Receipt} label="Waiting for payment" n={occ?.bill_pending} sub="Bill requested" tone="bg-emerald-100 text-emerald-700" alert={!!occ?.bill_pending} />
          </div>
        </section>

        {/* money */}
        <section aria-label="Summary" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <Kpi loading={q.isLoading} icon={IndianRupee} label="Sales" value={money(d?.cards.sales)} tone="bg-emerald-100 text-emerald-700" hint={`From ${d?.cards.bills ?? 0} paid bills`} />
          <Kpi loading={q.isLoading} icon={ShoppingBag} label="Orders taken" value={d?.cards.orders} tone="bg-sky-100 text-sky-700" />
          <Kpi loading={q.isLoading} icon={TrendingUp} label="Average bill" value={money(d?.cards.average_bill_value)} tone="bg-violet-100 text-violet-700" hint="Per customer bill" />
          <Kpi loading={q.isLoading} icon={Receipt} label="Bills paid" value={d?.cards.bills} tone="bg-amber-100 text-amber-700" />
        </section>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2"><CardHeader><CardTitle>Sales trend</CardTitle></CardHeader><CardBody>
            {q.isLoading ? <Skeleton className="h-48" /> : d && d.sales_by_day.some((x: any) => Number(x.total) > 0) ? <BarChart data={d.sales_by_day.map((x: any) => ({ label: x.date, value: Number(x.total) }))} /> : <Empty title="No sales in this period" hint="Paid bills will draw the chart." />}
          </CardBody></Card>

          <Card><CardHeader><CardTitle>Tables</CardTitle><Link href="/tables" className="text-xs text-brand-700">Open</Link></CardHeader><CardBody>
            {occ && <>
              <div className="flex h-4 overflow-hidden rounded-full bg-slate-100" role="img" aria-label="Table occupancy">
                <div className="bg-emerald-500" style={{ width: `${(occ.available / total) * 100}%` }} /><div className="bg-amber-500" style={{ width: `${(occ.occupied / total) * 100}%` }} /><div className="bg-rose-500" style={{ width: `${(occ.bill_pending / total) * 100}%` }} />
              </div>
              <ul className="mt-4 space-y-2 text-sm">
                {[["Free", occ.available, "bg-emerald-500"], ["Eating", occ.occupied, "bg-amber-500"], ["Bill pending", occ.bill_pending, "bg-rose-500"]].map(([l, n, c]) => (
                  <li key={l as string} className="flex items-center justify-between"><span className="flex items-center gap-2"><span className={`h-2.5 w-2.5 rounded-full ${c}`} />{l}</span><b className="tabular-nums">{n as number}</b></li>))}
              </ul>
            </>}
          </CardBody></Card>

          <Card><CardHeader><CardTitle>How customers paid</CardTitle></CardHeader><CardBody className="space-y-3 text-sm">
            {d?.payment_methods.length ? d.payment_methods.map((p: any) => (
              <div key={p.method}><div className="mb-1 flex justify-between"><span className="font-medium uppercase">{p.method} <span className="font-normal text-slate-400">· {p.count}</span></span><b className="tabular-nums">{money(p.total)}</b></div>
                <div className="h-2 rounded-full bg-slate-100"><div className={cn("h-2 rounded-full", pay[p.method] ?? "bg-slate-500")} style={{ width: `${(Number(p.total) / payTotal) * 100}%` }} /></div></div>)) : <Empty title="No payments yet" />}
          </CardBody></Card>

          <Card><CardHeader><CardTitle>Best sellers</CardTitle></CardHeader><CardBody className="space-y-3 text-sm">
            {d?.top_products.length ? d.top_products.map((p: any, i: number) => (
              <div key={p.name}><div className="mb-1 flex justify-between gap-2"><span className="flex min-w-0 items-center gap-2"><span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-600">{i + 1}</span><span className="truncate font-medium">{p.name}</span></span><b className="shrink-0 tabular-nums">{p.quantity} sold</b></div>
                <div className="h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-500" style={{ width: `${(p.quantity / topMax) * 100}%` }} /></div></div>)) : <Empty title="No sales yet" />}
          </CardBody></Card>

          <Card><CardHeader><CardTitle>Latest orders</CardTitle><Link href="/orders" className="text-xs text-brand-700">View all</Link></CardHeader>
            {d?.recent_orders.length ? <ul className="divide-y divide-slate-100 text-sm">{d.recent_orders.map((o: any) => (
              <li key={o.id} className="flex items-center gap-2 px-5 py-2.5"><div className="min-w-0 flex-1"><div className="truncate font-medium">{o.table_number === "Parcel" ? "Parcel" : `Table ${o.table_number}`} <span className="font-normal text-slate-400">#{o.order_number}</span></div><div className="text-xs text-slate-500">{fmtDateTime(o.created_at)}</div></div><StatusBadge status={o.status} /><b className="w-16 text-right tabular-nums">{money(o.subtotal)}</b></li>))}</ul> : <Empty title="No orders yet" />}
          </Card>
        </div>

        <Card><CardHeader><CardTitle>Recent bills</CardTitle><Link href="/bills" className="text-xs text-brand-700">View all</Link></CardHeader>
          {d?.recent_bills.length ? <ul className="divide-y divide-slate-100 text-sm">{d.recent_bills.map((b: any) => (
            <li key={b.id}><Link href={`/bills/${b.id}`} className="flex items-center gap-3 px-5 py-2.5 hover:bg-slate-50"><span className="w-14 font-semibold text-brand-700">#{b.bill_number}</span><span className="min-w-0 flex-1 truncate">{b.table_number === "Parcel" || String(b.table_number).startsWith("Parcel") ? b.table_number : `Table ${b.table_number}`}<span className="ml-2 text-xs uppercase text-slate-400">{b.payment_method}</span></span><span className="hidden text-xs text-slate-500 sm:block">{fmtDateTime(b.created_at)}</span><StatusBadge status={b.status} /><b className="w-20 text-right tabular-nums">{money(b.grand_total)}</b></Link></li>))}</ul> : <Empty title="No bills yet" hint="Paid bills appear here." />}
        </Card>
      </>}
    </div>
  );
}
