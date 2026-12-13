"use client";
import { useQuery } from "@tanstack/react-query";
import { PackageCheck, Plus } from "lucide-react";
import { useState } from "react";
import OrderPanel from "@/features/orders/order-panel";
import { Button, Card, Empty, ErrorState, Modal, PageHeader, Pager, Select, Skeleton, StatusBadge, Table, Td, Th } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime, money } from "@/lib/utils";
import type { Order, OrderSummary, Page } from "@/types";

export default function Orders() {
  const [status, setStatus] = useState(""); const [page, setPage] = useState(1); const [view, setView] = useState<string | null>(null);
  const [parcel, setParcel] = useState<{ id: string | null } | null>(null);
  const parcels = useQuery({ queryKey: ["orders", "parcels"], queryFn: () => api<Page<OrderSummary>>("/orders", { params: { order_type: "parcel", active_only: true, page_size: 50 } }), refetchInterval: 15_000 });
  const q = useQuery({ queryKey: ["orders", status, page], queryFn: () => api<Page<OrderSummary>>("/orders", { params: { status, page, page_size: 20 } }), placeholderData: (p) => p });
  const o = useQuery({ queryKey: ["order", view], enabled: !!view, queryFn: () => api<Order>(`/orders/${view}`) });
  return (
    <>
      <PageHeader title="Orders" actions={<><Button onClick={() => setParcel({ id: null })}><Plus className="h-4 w-4" />New parcel</Button><Select aria-label="Status" className="w-44" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option><option value="running">Running</option><option value="bill_pending">Bill pending</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></Select></>} />
      {!!parcels.data?.items.length && <section className="mb-5" aria-label="Open parcel orders">
        <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-700"><PackageCheck className="h-4 w-4" />Open parcels ({parcels.data.items.length})</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {parcels.data.items.map((p) => <button key={p.id} onClick={() => setParcel({ id: p.id })} className="rounded-xl border border-slate-200 bg-white p-3 text-left shadow-sm transition hover:border-brand-600 hover:shadow">
            <div className="flex items-center justify-between"><span className="font-semibold text-brand-700">#{p.order_number}</span><StatusBadge status={p.status} /></div>
            <div className="mt-1 truncate text-sm text-slate-700">{p.customer_name || "Walk-in customer"}</div>
            <div className="mt-1 flex justify-between text-xs text-slate-500"><span>{p.item_count} item(s) · {fmtDateTime(p.created_at)}</span><b className="text-sm text-slate-900">{money(p.subtotal)}</b></div>
          </button>)}
        </div>
      </section>}
      <Card>
        {q.isLoading ? <Skeleton className="m-5 h-40" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.items.length ? <Empty title="No orders" hint="Orders you take from the Tables page appear here." /> : <>
          <Table><thead><tr><Th>Order</Th><Th>Table</Th><Th>Items</Th><Th>Status</Th><Th>Created</Th><Th className="text-right">Subtotal</Th></tr></thead><tbody>
            {q.data.items.map((r) => <tr key={r.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setView(r.id)}><Td className="font-medium text-brand-700">#{r.order_number}</Td><Td>{r.table_number}</Td><Td>{r.item_count}</Td><Td><StatusBadge status={r.status} /></Td><Td>{fmtDateTime(r.created_at)}</Td><Td className="text-right">{money(r.subtotal)}</Td></tr>)}
          </tbody></Table><Pager page={page} pageSize={20} total={q.data.total} onChange={setPage} /></>}
      </Card>
      <Modal open={!!view} onClose={() => setView(null)} title={o.data ? `Order #${o.data.order_number} · Table ${o.data.table_number}` : "Order"}>
        {o.data && <><StatusBadge status={o.data.status} /><ul className="mt-3 divide-y text-sm">{o.data.items.map((i) => <li key={i.id} className={`flex justify-between py-2 ${i.is_cancelled ? "text-slate-400 line-through" : ""}`}><span>{i.quantity} × {i.product_name}{i.notes && <em className="text-slate-500"> — {i.notes}</em>}</span><span>{money(i.line_total)}</span></li>)}</ul><p className="mt-3 text-right text-lg font-bold">{money(o.data.subtotal)}</p></>}
      </Modal>
      {parcel && <OrderPanel table={null} orderId={parcel.id} onClose={() => setParcel(null)} />}
    </>
  );
}
