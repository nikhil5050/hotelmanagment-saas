"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ChefHat, Minus, Plus, Receipt, ShoppingBag, X } from "lucide-react";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Button, ErrorState, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import type { PublicMenu, PublicOrder } from "@/types";

type Cart = Record<string, { qty: number; notes: string }>;
const stageText: Record<string, string> = { new: "Order received", preparing: "Being prepared", ready: "Ready — on its way to you", done: "Served" };

// Guest page opened by scanning the table QR. No login: the token in the URL identifies the table.
export default function GuestOrder() {
  const { token } = useParams<{ token: string }>();
  const qc = useQueryClient();
  const base = `/public/t/${token}`;
  const q = useQuery({ queryKey: ["guest", token], queryFn: () => api<PublicMenu>(base, { auth: false }), refetchInterval: 10_000, retry: false });
  const [cart, setCart] = useState<Cart>({});
  const [name, setName] = useState("");
  const [cartOpen, setCartOpen] = useState(false);
  const [cat, setCat] = useState<string | null>(null);

  const products = useMemo(() => Object.fromEntries((q.data?.categories ?? []).flatMap((c) => c.products).map((p) => [p.id, p])), [q.data]);
  const lines = Object.entries(cart).filter(([id, l]) => l.qty > 0 && products[id]);
  const count = lines.reduce((n, [, l]) => n + l.qty, 0);
  const total = lines.reduce((n, [id, l]) => n + Number(products[id].price) * l.qty, 0);
  const cur = q.data?.currency;
  const setQty = (id: string, d: number) => setCart((c) => ({ ...c, [id]: { notes: c[id]?.notes ?? "", qty: Math.max(0, Math.min(99, (c[id]?.qty ?? 0) + d)) } }));

  const place = useMutation({
    mutationFn: () => api<PublicOrder>(`${base}/orders`, { auth: false, body: { customer_name: name.trim() || null, items: lines.map(([id, l]) => ({ product_id: id, quantity: l.qty, notes: l.notes.trim() || null })) } }),
    onSuccess: () => { setCart({}); setCartOpen(false); qc.invalidateQueries({ queryKey: ["guest", token] }); toast.success(m?.kitchen_enabled === false ? "Order placed!" : "Order sent to the kitchen!"); },
    onError: (e: any) => { toast.error(e.message); qc.invalidateQueries({ queryKey: ["guest", token] }); },
  });
  const bill = useMutation({
    mutationFn: () => api<PublicOrder>(`${base}/request-bill`, { auth: false, method: "POST" }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["guest", token] }); toast.success("Bill is ready — please pay at the counter"); },
    onError: (e: any) => toast.error(e.message),
  });

  if (q.isLoading) return <div className="mx-auto max-w-lg space-y-3 p-4"><Skeleton className="h-16" /><Skeleton className="h-10" />{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-24" />)}</div>;
  if (q.isError || !q.data) return <div className="mx-auto max-w-lg p-6 text-center"><ErrorState error={new Error("This QR code is no longer valid. Please ask our staff for help.")} /></div>;
  const m = q.data;
  const cats = m.categories;
  const active = cat ?? cats[0]?.id;
  const order = m.order;

  return (
    <div className="mx-auto min-h-screen max-w-lg bg-slate-50 pb-[calc(7rem+var(--hud,0px))]">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-center gap-3">
          {m.logo_url && <img src={m.logo_url} alt="" className="h-10 w-10 rounded-lg object-cover" />}
          <div className="min-w-0 flex-1"><h1 className="truncate font-semibold text-slate-900">{m.restaurant_name}</h1><p className="text-xs text-slate-500">Table {m.table_number}</p></div>
        </div>
        {!!cats.length && <div className="-mx-4 mt-3 flex gap-2 overflow-x-auto px-4 pb-0.5">{cats.map((c) => (
          <button key={c.id} onClick={() => { setCat(c.id); document.getElementById(`cat-${c.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }); }}
            className={cn("shrink-0 rounded-full border px-3.5 py-1.5 text-sm font-medium", active === c.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200 bg-white text-slate-700")}>{c.name}</button>))}</div>}
      </header>

      {!m.can_order && <div className="m-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">Online ordering is unavailable right now. Please ask our staff to take your order.</div>}

      {order && (
        <section className="m-4 rounded-2xl border border-emerald-200 bg-white p-4 shadow-sm" aria-label="Your order">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold text-slate-900"><ChefHat className="h-4 w-4 text-emerald-600" />Your order #{order.order_number}</div>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800">{order.status === "bill_pending" ? "Bill requested" : m.kitchen_enabled ? stageText[order.kitchen_stage] : "Order placed"}</span>
          </div>
          <ul className="mt-3 divide-y divide-slate-100 text-sm">{order.items.map((i, k) => (
            <li key={k} className="flex justify-between gap-3 py-1.5"><span>{i.quantity} × {i.product_name}{i.notes && <span className="block text-xs text-slate-500">{i.notes}</span>}</span><span className="tabular-nums text-slate-700">{money(i.line_total, cur)}</span></li>))}</ul>
          <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 font-semibold"><span>Subtotal</span><span className="tabular-nums">{money(order.subtotal, cur)}</span></div>
          <p className="mt-1 text-xs text-slate-500">Taxes (if any) are added on the final bill.</p>
          {order.status === "bill_pending"
            ? <div className="mt-3 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900"><p className="flex items-center gap-2 font-semibold"><CheckCircle2 className="h-4 w-4 shrink-0" />Your bill is ready</p><p className="mt-1">Please go to the <b>counter</b> and pay. Tell the cashier <b>Table {m.table_number}</b>. Cash, UPI and card are accepted there.</p></div>
            : <Button variant="secondary" className="mt-3 w-full" loading={bill.isPending} onClick={() => bill.mutate()}><Receipt className="h-4 w-4" />Get my bill ready</Button>}
        </section>)}

      <main className="space-y-6 px-4 pt-2">
        {cats.map((c) => (
          <section key={c.id} id={`cat-${c.id}`} className="scroll-mt-32">
            <h2 className="mb-2 text-base font-semibold text-slate-900">{c.name}</h2>
            <div className="space-y-2.5">{c.products.map((p) => { const n = cart[p.id]?.qty ?? 0; return (
              <div key={p.id} className={cn("flex gap-3 rounded-xl border border-slate-200 bg-white p-3", !p.is_available && "opacity-55")}>
                {p.image_url && <img src={p.image_url} alt="" loading="lazy" className="h-20 w-20 shrink-0 rounded-lg object-cover" />}
                <div className="flex min-w-0 flex-1 flex-col">
                  <div className="font-medium text-slate-900">{p.name}</div>
                  {p.description && <p className="line-clamp-2 text-xs text-slate-500">{p.description}</p>}
                  <div className="mt-auto flex items-center justify-between pt-2">
                    <span className="font-semibold tabular-nums">{money(p.price, cur)}</span>
                    {!p.is_available ? <span className="text-xs font-medium text-slate-500">Unavailable</span> : !m.can_order ? null : n === 0
                      ? <button onClick={() => setQty(p.id, 1)} className="rounded-lg border border-brand-600 px-4 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50">Add</button>
                      : <div className="flex items-center gap-2 rounded-lg bg-brand-600 text-white"><button aria-label={`Remove one ${p.name}`} onClick={() => setQty(p.id, -1)} className="p-1.5"><Minus className="h-4 w-4" /></button><span className="min-w-5 text-center text-sm font-semibold tabular-nums">{n}</span><button aria-label={`Add one ${p.name}`} onClick={() => setQty(p.id, 1)} className="p-1.5"><Plus className="h-4 w-4" /></button></div>}
                  </div>
                </div>
              </div>); })}</div>
          </section>))}
        {!cats.length && <p className="py-10 text-center text-sm text-slate-500">The menu is not available yet.</p>}
      </main>

      {count > 0 && !cartOpen && (
        <div className="fixed inset-x-0 z-30 mx-auto max-w-lg p-3" style={{ bottom: "var(--hud, 0px)" }}>
          <button onClick={() => setCartOpen(true)} className="flex w-full items-center justify-between rounded-xl bg-brand-600 px-4 py-3.5 font-semibold text-white shadow-lg">
            <span className="flex items-center gap-2"><ShoppingBag className="h-5 w-5" />{count} item{count > 1 ? "s" : ""}</span><span className="tabular-nums">View cart · {money(total, cur)}</span>
          </button>
        </div>)}

      {cartOpen && (
        <div className="fixed inset-0 z-40 flex items-end bg-slate-900/50" onMouseDown={(e) => e.target === e.currentTarget && setCartOpen(false)}>
          <div role="dialog" aria-modal="true" aria-label="Your cart" className="mx-auto flex max-h-[90dvh] w-full max-w-lg flex-col rounded-t-2xl bg-white">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3"><h2 className="font-semibold">Your cart · Table {m.table_number}</h2><button aria-label="Close" onClick={() => setCartOpen(false)} className="p-1"><X className="h-5 w-5" /></button></div>
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {lines.map(([id, l]) => (
                <div key={id} className="rounded-xl border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2"><span className="font-medium">{products[id].name}</span><span className="tabular-nums text-sm">{money(Number(products[id].price) * l.qty, cur)}</span></div>
                  <div className="mt-2 flex items-center gap-3">
                    <div className="flex items-center gap-2 rounded-lg border border-slate-200"><button aria-label="Less" onClick={() => setQty(id, -1)} className="p-1.5"><Minus className="h-4 w-4" /></button><span className="min-w-5 text-center text-sm font-semibold">{l.qty}</span><button aria-label="More" onClick={() => setQty(id, 1)} className="p-1.5"><Plus className="h-4 w-4" /></button></div>
                    <input value={l.notes} maxLength={300} onChange={(e) => setCart((c) => ({ ...c, [id]: { ...c[id], notes: e.target.value } }))} placeholder="Note (e.g. less spicy)" className="h-9 min-w-0 flex-1 rounded-lg border border-slate-200 px-3 text-sm" />
                  </div>
                </div>))}
              <input value={name} maxLength={100} onChange={(e) => setName(e.target.value)} placeholder="Your name (optional)" className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm" />
            </div>
            <div className="border-t border-slate-100 p-4 pb-[calc(1rem+var(--hud,0px))]">
              <div className="mb-3 flex justify-between font-semibold"><span>Subtotal</span><span className="tabular-nums">{money(total, cur)}</span></div>
              <Button size="lg" className="w-full" loading={place.isPending} onClick={() => place.mutate()}>Place order</Button>
            </div>
          </div>
        </div>)}
    </div>
  );
}
