"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Minus, Plus, Receipt, Search, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import BillDialog from "@/features/billing/bill-dialog";
import { Button, Confirm, Empty, Input, Modal, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import { useMe } from "@/hooks/use-me";
import type { Category, Order, Page, Product, TableRow } from "@/types";

type Draft = Record<string, { product: Product; quantity: number; notes: string }>;

export default function OrderPanel({ table, onClose }: { table: TableRow; onClose: () => void }) {
  const qc = useQueryClient();
  const me = useMe();
  const canWrite = me.data?.subscription_allows_write !== false;
  const [orderId, setOrderId] = useState<string | null>(table.active_order_id);
  const [draft, setDraft] = useState<Draft>({});
  const [cat, setCat] = useState<string>("");
  const [search, setSearch] = useState("");
  const [bill, setBill] = useState(false);
  const [cancel, setCancel] = useState(false);

  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/categories") });
  const prods = useQuery({ queryKey: ["products", "menu"], queryFn: () => api<Page<Product>>("/products", { params: { available_only: true, page_size: 200 } }) });
  const order = useQuery({ queryKey: ["order", orderId], enabled: !!orderId, queryFn: () => api<Order>(`/orders/${orderId}`) });

  const refresh = () => { qc.invalidateQueries({ queryKey: ["tables"] }); qc.invalidateQueries({ queryKey: ["order"] }); qc.invalidateQueries({ queryKey: ["orders"] }); };
  const err = (e: any) => toast.error(e.message);
  const payload = () => Object.values(draft).map((d) => ({ product_id: d.product.id, quantity: d.quantity, notes: d.notes || null }));

  const create = useMutation({ mutationFn: () => api<Order>("/orders", { body: { table_id: table.id, items: payload() } }), onSuccess: (o) => { setOrderId(o.id); setDraft({}); refresh(); toast.success(`Order #${o.order_number} started`); }, onError: err });
  const add = useMutation({ mutationFn: () => api<Order>(`/orders/${orderId}/items`, { body: { items: payload() } }), onSuccess: () => { setDraft({}); refresh(); toast.success("Items added"); }, onError: err });
  const upd = useMutation({ mutationFn: (v: { id: string; quantity: number }) => api(`/orders/${orderId}/items/${v.id}`, { method: "PATCH", body: { quantity: v.quantity } }), onSuccess: refresh, onError: err });
  const rem = useMutation({ mutationFn: (id: string) => api(`/orders/${orderId}/items/${id}`, { method: "DELETE" }), onSuccess: refresh, onError: err });
  const reqBill = useMutation({ mutationFn: () => api(`/orders/${orderId}/request-bill`, { method: "POST" }), onSuccess: () => { refresh(); setBill(true); }, onError: err });
  const cancelOrder = useMutation({ mutationFn: () => api(`/orders/${orderId}/status`, { method: "PATCH", body: { status: "cancelled" } }), onSuccess: () => { refresh(); toast.success("Order cancelled"); onClose(); }, onError: err });

  const products = useMemo(() => (prods.data?.items ?? []).filter((p) => (!cat || p.category_id === cat) && (!search || p.name.toLowerCase().includes(search.toLowerCase()))), [prods.data, cat, search]);
  const bump = (p: Product, d: number) => setDraft((cur) => {
    const q = (cur[p.id]?.quantity ?? 0) + d; const next = { ...cur };
    if (q <= 0) delete next[p.id]; else next[p.id] = { product: p, quantity: q, notes: cur[p.id]?.notes ?? "" };
    return next;
  });
  const draftTotal = Object.values(draft).reduce((s, d) => s + Number(d.product.price) * d.quantity, 0);
  const live = order.data?.items.filter((i) => !i.is_cancelled) ?? [];
  const closed = order.data && !["running", "bill_pending"].includes(order.data.status);

  return (
    <>
      <Modal open onClose={onClose} wide title={`Table ${table.table_number}${order.data ? ` · Order #${order.data.order_number}` : " · New order"}`}>
        <div className="grid gap-4 md:grid-cols-5">
          {/* menu */}
          <section className="md:col-span-3" aria-label="Menu">
            <div className="relative mb-3"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input aria-label="Search menu" className="pl-9" placeholder="Search menu" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
            <div className="mb-3 flex gap-2 overflow-x-auto pb-1">
              {[{ id: "", name: "All" }, ...(cats.data ?? [])].map((c) => <button key={c.id} onClick={() => setCat(c.id)} className={cn("shrink-0 rounded-full border px-3 py-1.5 text-sm", cat === c.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-300 bg-white")}>{c.name}</button>)}
            </div>
            {prods.isLoading ? <Skeleton className="h-40" /> : !products.length ? <Empty title="No items" hint="Add available products in the Products page." /> : (
              <div className="grid max-h-[48vh] grid-cols-2 gap-2 overflow-y-auto sm:grid-cols-3">
                {products.map((p) => { const n = draft[p.id]?.quantity ?? 0; return (
                  <div key={p.id} className={cn("rounded-lg border p-2 text-left", n ? "border-brand-600 bg-brand-50" : "border-slate-200")}>
                    <button disabled={!canWrite || !!closed} onClick={() => bump(p, 1)} className="block w-full text-left disabled:opacity-50" aria-label={`Add ${p.name}`}>
                      <div className="text-sm font-medium leading-tight">{p.name}</div><div className="text-xs text-slate-500">{money(p.price)}</div></button>
                    {n > 0 && <div className="mt-2 flex items-center justify-between"><Button size="icon" variant="secondary" aria-label={`Less ${p.name}`} onClick={() => bump(p, -1)}><Minus className="h-4 w-4" /></Button><b>{n}</b><Button size="icon" variant="secondary" aria-label={`More ${p.name}`} onClick={() => bump(p, 1)}><Plus className="h-4 w-4" /></Button></div>}
                  </div>); })}
              </div>)}
          </section>

          {/* order */}
          <section className="md:col-span-2 space-y-3" aria-label="Order">
            {order.data && <div className="flex items-center justify-between"><StatusBadge status={order.data.status} /><span className="text-xs text-slate-500">{live.length} line(s)</span></div>}
            {live.length > 0 && <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
              {live.map((i) => <li key={i.id} className="flex items-center gap-2 p-2">
                <div className="min-w-0 flex-1"><div className="truncate font-medium">{i.product_name}</div><div className="text-xs text-slate-500">{money(i.unit_price)}{i.notes && ` · ${i.notes}`}</div></div>
                {!closed && canWrite ? <div className="flex items-center gap-1"><Button size="icon" variant="ghost" aria-label="Decrease" disabled={i.quantity <= 1 || upd.isPending} onClick={() => upd.mutate({ id: i.id, quantity: i.quantity - 1 })}><Minus className="h-4 w-4" /></Button><b className="w-5 text-center">{i.quantity}</b><Button size="icon" variant="ghost" aria-label="Increase" disabled={upd.isPending} onClick={() => upd.mutate({ id: i.id, quantity: i.quantity + 1 })}><Plus className="h-4 w-4" /></Button><Button size="icon" variant="ghost" aria-label={`Remove ${i.product_name}`} disabled={live.length === 1} onClick={() => rem.mutate(i.id)}><Trash2 className="h-4 w-4 text-red-600" /></Button></div> : <b>×{i.quantity}</b>}
                <span className="w-20 text-right tabular-nums">{money(i.line_total)}</span></li>)}
            </ul>}
            {Object.keys(draft).length > 0 && <div className="rounded-lg border border-dashed border-brand-600 p-2">
              <p className="mb-1 text-xs font-semibold uppercase text-brand-700">{orderId ? "To add" : "New items"}</p>
              {Object.values(draft).map((d) => <div key={d.product.id} className="py-1 text-sm"><div className="flex justify-between"><span>{d.quantity} × {d.product.name}</span><span>{money(Number(d.product.price) * d.quantity)}</span></div>
                <Input aria-label={`Note for ${d.product.name}`} placeholder="Note (optional)" className="mt-1 h-8 text-xs" value={d.notes} onChange={(e) => setDraft({ ...draft, [d.product.id]: { ...d, notes: e.target.value } })} /></div>)}
              <div className="mt-1 flex justify-between border-t pt-1 text-sm font-semibold"><span>Subtotal</span><span>{money(draftTotal)}</span></div>
            </div>}
            {!orderId && !Object.keys(draft).length && <Empty title="Tap menu items to start" />}
            {order.data && <div className="flex justify-between text-lg font-bold"><span>Order total</span><span className="tabular-nums">{money(order.data.subtotal)}</span></div>}
            {!canWrite && <p role="alert" className="text-sm text-amber-700">Subscription inactive — you can view but not change orders.</p>}
            <div className="flex flex-col gap-2">
              {!orderId ? <Button size="lg" disabled={!Object.keys(draft).length || !canWrite} loading={create.isPending} onClick={() => create.mutate()}>Confirm order</Button> : <>
                {Object.keys(draft).length > 0 && <Button size="lg" loading={add.isPending} onClick={() => add.mutate()}>Add {Object.values(draft).reduce((s, d) => s + d.quantity, 0)} item(s) to order</Button>}
                {!closed && <Button size="lg" variant={Object.keys(draft).length ? "secondary" : "primary"} disabled={!!Object.keys(draft).length || !canWrite} loading={reqBill.isPending} onClick={() => reqBill.mutate()}><Receipt className="h-5 w-5" />Generate bill</Button>}
                {!closed && <Button variant="ghost" className="text-red-600" disabled={!canWrite} onClick={() => setCancel(true)}>Cancel order</Button>}
              </>}
            </div>
          </section>
        </div>
      </Modal>
      {bill && orderId && <BillDialog orderId={orderId} onClose={() => { setBill(false); refresh(); onClose(); }} />}
      <Confirm open={cancel} danger title="Cancel this order?" message="The table will become available. This is recorded in the audit log." confirmLabel="Cancel order" loading={cancelOrder.isPending} onClose={() => setCancel(false)} onConfirm={() => cancelOrder.mutate()} />
    </>
  );
}
