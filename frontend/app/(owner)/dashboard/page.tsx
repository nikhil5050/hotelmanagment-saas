"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import BarChart from "@/components/bar-chart";
import RangeFilter, { defaultRange, rangeParams } from "@/components/range-filter";
import { Card, CardBody, CardHeader, CardTitle, Empty, ErrorState, PageHeader, Stat, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime, money } from "@/lib/utils";

export default function Dashboard() {
  const [range, setRange] = useState(defaultRange);
  const ready = range.preset !== "custom" || (range.from && range.to);
  const q = useQuery({ queryKey: ["dashboard", range], enabled: !!ready, queryFn: () => api<any>("/reports/dashboard", { params: rangeParams(range) }), refetchInterval: 30_000 });
  const d = q.data;
  return (
    <>
      <PageHeader title="Dashboard" description="Live numbers from your finalized bills and orders" actions={<RangeFilter value={range} onChange={setRange} />} />
      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : <>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
          <Stat loading={q.isLoading} label="Sales" value={money(d?.cards.sales)} />
          <Stat loading={q.isLoading} label="Bills" value={d?.cards.bills} />
          <Stat loading={q.isLoading} label="Orders" value={d?.cards.orders} />
          <Stat loading={q.isLoading} label="Avg bill" value={money(d?.cards.average_bill_value)} />
          <Stat loading={q.isLoading} label="Active tables" value={d?.cards.active_tables} />
          <Stat loading={q.isLoading} label="Pending bills" value={d?.cards.pending_bills} />
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2"><CardHeader><CardTitle>Sales overview</CardTitle></CardHeader><CardBody>
            {d && d.sales_by_day.some((x: any) => Number(x.total) > 0) ? <BarChart data={d.sales_by_day.map((x: any) => ({ label: x.date, value: Number(x.total) }))} /> : <Empty title="No sales in this period" />}
          </CardBody></Card>
          <Card><CardHeader><CardTitle>Table occupancy</CardTitle></CardHeader><CardBody>
            {d && <div className="space-y-2 text-sm">
              {[["Available", d.table_occupancy.available, "bg-emerald-500"], ["Occupied", d.table_occupancy.occupied, "bg-amber-500"], ["Bill pending", d.table_occupancy.bill_pending, "bg-red-500"]].map(([l, n, c]) => (
                <div key={l as string} className="flex items-center justify-between"><span className="flex items-center gap-2"><span className={`h-2.5 w-2.5 rounded-full ${c}`} />{l}</span><b>{n as number}</b></div>))}
              <p className="pt-1 text-xs text-slate-500">{d.table_occupancy.total} tables total</p>
            </div>}
          </CardBody></Card>
          <Card><CardHeader><CardTitle>Payment methods</CardTitle></CardHeader><CardBody className="space-y-2 text-sm">
            {d?.payment_methods.map((p: any) => <div key={p.method} className="flex justify-between"><span className="uppercase">{p.method} <span className="text-slate-400">({p.count})</span></span><b>{money(p.total)}</b></div>)}
          </CardBody></Card>
          <Card><CardHeader><CardTitle>Best-selling products</CardTitle></CardHeader><CardBody className="space-y-2 text-sm">
            {d?.top_products.length ? d.top_products.map((p: any) => <div key={p.name} className="flex justify-between"><span className="truncate">{p.name}</span><b>{p.quantity} sold</b></div>) : <Empty title="No sales yet" />}
          </CardBody></Card>
          <Card><CardHeader><CardTitle>Recent orders</CardTitle><Link href="/orders" className="text-xs text-brand-700">View all</Link></CardHeader>
            {d?.recent_orders.length ? <Table><tbody>{d.recent_orders.map((o: any) => <tr key={o.id}><Td>#{o.order_number} · T{o.table_number}</Td><Td><StatusBadge status={o.status} /></Td><Td className="text-right">{money(o.subtotal)}</Td></tr>)}</tbody></Table> : <Empty title="No orders yet" />}
          </Card>
          <Card className="lg:col-span-3"><CardHeader><CardTitle>Recent bills</CardTitle><Link href="/bills" className="text-xs text-brand-700">View all</Link></CardHeader>
            {d?.recent_bills.length ? <Table><thead><tr><Th>Bill</Th><Th>Table</Th><Th>Payment</Th><Th>Status</Th><Th>Time</Th><Th className="text-right">Total</Th></tr></thead><tbody>
              {d.recent_bills.map((b: any) => <tr key={b.id}><Td><Link className="text-brand-700" href={`/bills/${b.id}`}>#{b.bill_number}</Link></Td><Td>{b.table_number}</Td><Td className="uppercase">{b.payment_method}</Td><Td><StatusBadge status={b.status} /></Td><Td>{fmtDateTime(b.created_at)}</Td><Td className="text-right">{money(b.grand_total)}</Td></tr>)}
            </tbody></Table> : <Empty title="No bills yet" hint="Finalized bills appear here." />}
          </Card>
        </div>
      </>}
    </>
  );
}
