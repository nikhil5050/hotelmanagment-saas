"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Minus, Plus, Receipt, Search, ShoppingBag, Trash2, UtensilsCrossed } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import BillDialog from "@/features/billing/bill-dialog";
import { Button, Confirm, Empty, Input, Modal, Skeleton, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import { useMe } from "@/hooks/use-me";
import { useSettings } from "@/hooks/use-settings";
import type { Category, Order, Page, Product, TableRow } from "@/types";

type Draft = Record<string, { product: Product; quantity: number; notes: string }>;

function Thumb({ src, name, className }: { src?: string | null; name: string; className?: string }) {
  return src
    // eslint-disable-next-line @next/next/no-img-element
    ? <img src={src} alt="" loading="lazy" className={cn("object-cover", className)} />
    : <div className={cn("flex items-center justify-center bg-gradient-to-br from-brand-50 to-slate-100 text-brand-600/60", className)} aria-hidden><UtensilsCrossed className="h-1/3 w-1/3" /><span className="sr-only">{name}</span></div>;
}

const kitchenLabel: Record<string, string> = { pending: "Sent to kitchen", preparing: "Preparing", ready: "Ready", served: "Served" };
const kitchenTone: Record<string, string> = { pending: "bg-slate-100 text-slate-600", preparing: "bg-amber-100 text-amber-800", ready: "bg-emerald-100 text-emerald-800", served: "bg-sky-100 text-sky-800" };

/** `table` = dine-in order for that table. `table = null` = parcel (takeaway) order; pass `orderId` to reopen one. */
export default function OrderPanel({ table, orderId: initialOrderId, onClose }: { table: TableRow | null; orderId?: string | null; onClose: () => void }) {
  const qc = useQueryClient();
  const me = useMe();
  const { kitchenOn } = useSettings();
  const canWrite = me.data?.subscription_allows_write !== false;
  const [orderId, setOrderId] = useState<string | null>(table ? table.active_order_id : initialOrderId ?? null);
  const [cust, setCust] = useState({ name: "", phone: "" });
  const [draft, setDraft] = useState<Draft>({});
  const [cat, setCat] = useState<string>("");
  const [search, setSearch] = useState("");
  const [bill, setBill] = useState(false);
  const [cancel, setCancel] = useState(false);
  const [tab, setTab] = useState<"menu" | "order">("menu"); // phones show one pane at a time

  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/categories") });
  const prods = useQuery({ queryKey: ["products", "menu"], queryFn: () => api<Page<Product>>("/products", { params: { available_only: true, page_size: 200 } }) });
  const order = useQuery({ queryKey: ["order", orderId], enabled: !!orderId, queryFn: () => api<Order>(`/orders/${orderId}`), refetchInterval: 10_000 });

  const refresh = () => { qc.invalidateQueries({ queryKey: ["tables"] }); qc.invalidateQueries({ queryKey: ["kitchen"] }); qc.invalidateQueries({ queryKey: ["order"] }); qc.invalidateQueries({ queryKey: ["orders"] }); };
  const err = (e: any) => toast.error(e.message);
  const payload = () => Object.values(draft).map((d) => ({ product_id: d.product.id, quantity: d.quantity, notes: d.notes || null }));

  const create = useMutation({ mutationFn: () => api<Order>("/orders", { body: table ? { table_id: table.id, items: payload() } : { order_type: "parcel", customer_name: cust.name.trim() || null, customer_phone: cust.phone.trim() || null, items: payload() } }), onSuccess: (o) => { setOrderId(o.id); setDraft({}); setTab("order"); refresh(); toast.success(o.token ? `Parcel ${o.token}${kitchenOn ? " sent to kitchen" : " created"}` : `Order #${o.order_number} started`); }, onError: err });
  const add = useMutation({ mutationFn: () => api<Order>(`/orders/${orderId}/items`, { body: { items: payload() } }), onSuccess: () => { setDraft({}); refresh(); toast.success("Items added"); }, onError: err });
  const upd = useMutation({ mutationFn: (v: { id: string; quantity: number }) => api(`/orders/${orderId}/items/${v.id}`, { method: "PATCH", body: { quantity: v.quantity } }), onSuccess: refresh, onError: err });
  const rem = useMutation({ mutationFn: (id: string) => api(`/orders/${orderId}/items/${id}`, { method: "DELETE" }), onSuccess: refresh, onError: err });
  const reqBill = useMutation({ mutationFn: () => api(`/orders/${orderId}/request-bill`, { method: "POST" }), onSuccess: () => { refresh(); setBill(true); }, onError: err });
  const cancelOrder = useMutation({ mutationFn: () => api(`/orders/${orderId}/status`, { method: "PATCH", body: { status: "cancelled" } }), onSuccess: () => { refresh(); toast.success("Order cancelled"); onClose(); }, onError: err });

  const all = prods.data?.items ?? [];
  const imageOf = useMemo(() => new Map(all.map((p) => [p.id, p.image_url])), [all]);
  const products = useMemo(() => all.filter((p) => (!cat || p.category_id === cat) && (!search || p.name.toLowerCase().includes(search.toLowerCase()))), [all, cat, search]);
  const bump = (p: Product, d: number) => setDraft((cur) => {
    const q = (cur[p.id]?.quantity ?? 0) + d; const next = { ...cur };
    if (q <= 0) delete next[p.id]; else next[p.id] = { product: p, quantity: q, notes: cur[p.id]?.notes ?? "" };
    return next;
  });
  const draftList = Object.values(draft);
  const draftCount = draftList.reduce((s, d) => s + d.quantity, 0);
  const draftTotal = draftList.reduce((s, d) => s + Number(d.product.price) * d.quantity, 0);
  const live = order.data?.items.filter((i) => !i.is_cancelled) ?? [];
  const closed = order.data && !["running", "bill_pending"].includes(order.data.status);
  const lockedMenu = !canWrite || !!closed;
  const hasDraft = draftList.length > 0;

  return (
    <>
      <Modal open onClose={onClose} full title={`${table ? `Table ${table.table_number}` : `Parcel${order.data?.token ? ` ${order.data.token}` : ""}`}${order.data ? ` · Order #${order.data.order_number}` : " · New order"}`}>
        <div className="flex h-full min-h-0 flex-col md:grid md:grid-cols-5 md:grid-rows-[minmax(0,1fr)]">
          {/* phone: switch between menu and order */}
          <div className="grid shrink-0 grid-cols-2 gap-1 border-b border-slate-200 bg-slate-50 p-1.5 md:hidden" role="tablist">
            {([["menu", "Menu"], ["order", `Order${hasDraft || live.length ? ` (${hasDraft ? draftCount : live.length})` : ""}`]] as const).map(([k, label]) => (
              <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-lg py-2 text-sm font-semibold", tab === k ? "bg-white text-brand-700 shadow-sm" : "text-slate-500")}>{label}</button>))}
          </div>

          {/* ---------- MENU ---------- */}
          <section aria-label="Menu" className={cn("min-h-0 flex-1 flex-col md:col-span-3 md:flex md:border-r md:border-slate-200", tab === "order" ? "hidden" : "flex")}>
            <div className="shrink-0 space-y-3 border-b border-slate-100 p-3">
              <div className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input aria-label="Search menu" className="h-11 rounded-xl pl-9" placeholder="Search dishes…" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
              <div className="-mx-3 flex gap-2 overflow-x-auto px-3 pb-0.5">
                {[{ id: "", name: "All" }, ...(cats.data ?? [])].map((c) => (
                  <button key={c.id} onClick={() => setCat(c.id)} className={cn("shrink-0 rounded-full border px-4 py-1.5 text-sm font-medium transition-colors", cat === c.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200 bg-white text-slate-700 hover:border-slate-300")}>{c.name}</button>))}
              </div>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto bg-slate-50 p-3">
              {prods.isLoading ? <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-52 rounded-2xl" />)}</div>
                : !products.length ? <Empty title="No items" hint={search ? "Nothing matches your search." : "Add available products in the Products page."} />
                : <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                  {products.map((p) => { const n = draft[p.id]?.quantity ?? 0; return (
                    <div key={p.id} className={cn("flex flex-col overflow-hidden rounded-2xl border bg-white shadow-sm transition", n ? "border-brand-600 ring-2 ring-brand-600/20" : "border-slate-200")}>
                      <button disabled={lockedMenu} onClick={() => bump(p, 1)} className="block w-full text-left disabled:opacity-60" aria-label={`Add ${p.name}`}>
                        <div className="relative aspect-[4/3] w-full bg-slate-100">
                          <Thumb src={p.image_url} name={p.name} className="h-full w-full" />
                          {n > 0 && <span className="absolute right-2 top-2 flex h-6 min-w-6 items-center justify-center rounded-full bg-brand-600 px-1.5 text-xs font-bold text-white shadow">{n}</span>}
                        </div>
                        <div className="p-2.5 pb-1.5">
                          <div className="line-clamp-2 min-h-[2.5rem] text-sm font-semibold leading-snug text-slate-800">{p.name}</div>
                          <div className="mt-1 text-base font-bold text-brand-700">{money(p.price)}</div>
                        </div>
                      </button>
                      <div className="mt-auto px-2.5 pb-2.5">
                        {n > 0
                          ? <div className="flex items-center justify-between rounded-xl bg-brand-50 p-1"><Button size="icon" variant="secondary" className="h-9 w-9 rounded-lg" aria-label={`Less ${p.name}`} onClick={() => bump(p, -1)}><Minus className="h-4 w-4" /></Button><b className="text-base tabular-nums">{n}</b><Button size="icon" className="h-9 w-9 rounded-lg" aria-label={`More ${p.name}`} onClick={() => bump(p, 1)}><Plus className="h-4 w-4" /></Button></div>
                          : <Button size="sm" variant="secondary" className="h-9 w-full rounded-xl" disabled={lockedMenu} onClick={() => bump(p, 1)}><Plus className="h-4 w-4" />Add</Button>}
                      </div>
                    </div>); })}
                </div>}
            </div>
            {/* phone cart bar */}
            <div className="shrink-0 border-t border-slate-200 bg-white p-3 pb-[calc(0.75rem+var(--hud,0px))] md:hidden">
              <Button size="lg" className="w-full justify-between rounded-xl" disabled={!hasDraft && !orderId} onClick={() => setTab("order")}>
                <span className="flex items-center gap-2"><ShoppingBag className="h-5 w-5" />{hasDraft ? `${draftCount} item(s) selected` : orderId ? `Order #${order.data?.order_number ?? ""}` : "Tap dishes to add"}</span>
                <span className="tabular-nums">{hasDraft ? money(draftTotal) : order.data ? money(order.data.subtotal) : ""}</span>
              </Button>
            </div>
          </section>

          {/* ---------- ORDER ---------- */}
          <section aria-label="Order" className={cn("min-h-0 flex-1 flex-col bg-white md:col-span-2 md:flex", tab === "menu" ? "hidden" : "flex")}>
            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
              <button onClick={() => setTab("menu")} className="flex items-center gap-1 text-sm font-medium text-brand-700 md:hidden"><ArrowLeft className="h-4 w-4" />Add more items</button>
              {!table && !orderId && <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5">
                <Input aria-label="Customer name" placeholder="Customer name" maxLength={100} value={cust.name} onChange={(e) => setCust({ ...cust, name: e.target.value })} />
                <Input aria-label="Customer phone" placeholder="Phone" inputMode="tel" maxLength={20} value={cust.phone} onChange={(e) => setCust({ ...cust, phone: e.target.value })} />
              </div>}
              {order.data && <div className="flex items-center justify-between"><StatusBadge status={order.data.status} /><span className="text-xs text-slate-500">{order.data.customer_name ? `${order.data.customer_name} · ` : ""}{live.length} line(s)</span></div>}
              {live.length > 0 && <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 text-sm">
                {live.map((i) => <li key={i.id} className="flex items-center gap-2.5 p-2.5">
                  <Thumb src={i.product_id ? imageOf.get(i.product_id) : null} name={i.product_name} className="h-11 w-11 shrink-0 rounded-lg" />
                  <div className="min-w-0 flex-1"><div className="truncate font-medium">{i.product_name}</div><div className="text-xs text-slate-500">{money(i.unit_price)}{i.notes && ` · ${i.notes}`}</div>{kitchenOn && <span className={cn("mt-0.5 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold", kitchenTone[i.kitchen_status])}>{kitchenLabel[i.kitchen_status]}</span>}</div>
                  {!closed && canWrite ? <div className="flex items-center"><Button size="icon" variant="ghost" aria-label="Decrease" disabled={i.quantity <= 1 || upd.isPending} onClick={() => upd.mutate({ id: i.id, quantity: i.quantity - 1 })}><Minus className="h-4 w-4" /></Button><b className="w-5 text-center tabular-nums">{i.quantity}</b><Button size="icon" variant="ghost" aria-label="Increase" disabled={upd.isPending} onClick={() => upd.mutate({ id: i.id, quantity: i.quantity + 1 })}><Plus className="h-4 w-4" /></Button><Button size="icon" variant="ghost" aria-label={`Remove ${i.product_name}`} disabled={live.length === 1} onClick={() => rem.mutate(i.id)}><Trash2 className="h-4 w-4 text-red-600" /></Button></div> : <b>×{i.quantity}</b>}
                  <span className="w-16 shrink-0 text-right font-medium tabular-nums">{money(i.line_total)}</span></li>)}
              </ul>}
              {hasDraft && <div className="rounded-xl border border-dashed border-brand-600 bg-brand-50/40 p-2.5">
                <p className="mb-1 text-xs font-semibold uppercase text-brand-700">{orderId ? "To add" : "New items"}</p>
                {draftList.map((d) => <div key={d.product.id} className="py-1.5 text-sm"><div className="flex items-center justify-between gap-2"><span className="min-w-0 truncate">{d.quantity} × {d.product.name}</span><span className="shrink-0 tabular-nums">{money(Number(d.product.price) * d.quantity)}</span></div>
                  <Input aria-label={`Note for ${d.product.name}`} placeholder="Note (optional)" className="mt-1 h-8 text-xs" value={d.notes} onChange={(e) => setDraft({ ...draft, [d.product.id]: { ...d, notes: e.target.value } })} /></div>)}
                <div className="mt-1 flex justify-between border-t border-brand-600/20 pt-1.5 text-sm font-semibold"><span>Subtotal</span><span className="tabular-nums">{money(draftTotal)}</span></div>
              </div>}
              {!orderId && !hasDraft && <Empty title="Tap menu items to start" />}
              {!canWrite && <p role="alert" className="text-sm text-amber-700">Subscription inactive — you can view but not change orders.</p>}
            </div>

            {/* actions stay visible at the bottom, never scrolled away */}
            <div className="shrink-0 space-y-2 border-t border-slate-200 bg-white p-3 pb-[calc(0.75rem+var(--hud,0px))] md:pb-3">
              {order.data && <div className="flex justify-between text-lg font-bold"><span>Order total</span><span className="tabular-nums">{money(order.data.subtotal)}</span></div>}
              {!orderId ? <Button size="lg" className="w-full rounded-xl" disabled={!hasDraft || !canWrite} loading={create.isPending} onClick={() => create.mutate()}>Confirm order{hasDraft ? ` · ${money(draftTotal)}` : ""}</Button> : <>
                {hasDraft && <Button size="lg" className="w-full rounded-xl" loading={add.isPending} onClick={() => add.mutate()}>Add {draftCount} item(s) to order</Button>}
                {!closed && <Button size="lg" className="w-full rounded-xl" variant={hasDraft ? "secondary" : "primary"} disabled={hasDraft || !canWrite} loading={reqBill.isPending} onClick={() => reqBill.mutate()}><Receipt className="h-5 w-5" />Generate bill</Button>}
                {!closed && <Button variant="ghost" className="w-full text-red-600" disabled={!canWrite} onClick={() => setCancel(true)}>Cancel order</Button>}
              </>}
            </div>
          </section>
        </div>
      </Modal>
      {bill && orderId && <BillDialog orderId={orderId} onClose={() => { setBill(false); refresh(); onClose(); }} />}
      <Confirm open={cancel} danger title="Cancel this order?" message={kitchenOn ? "Any food still in the kitchen is dropped from the kitchen screen. This is recorded in the audit log." : "This is recorded in the audit log."} confirmLabel="Cancel order" loading={cancelOrder.isPending} onClose={() => setCancel(false)} onConfirm={() => cancelOrder.mutate()} />
    </>
  );
}
