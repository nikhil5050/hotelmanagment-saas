"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Printer } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Button, ErrorState, Input, Modal, Select, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, money, newKey } from "@/lib/utils";
import type { Bill, BillPreview } from "@/types";

const METHODS = ["cash", "upi", "card"] as const;

export default function BillDialog({ orderId, onClose }: { orderId: string; onClose: () => void }) {
  const qc = useQueryClient();
  const [dtype, setDtype] = useState<"none" | "amount" | "percent">("none");
  const [dval, setDval] = useState("");
  const [method, setMethod] = useState<(typeof METHODS)[number]>("cash");
  const [split, setSplit] = useState(false); // pay part in one method, part in another
  const [amts, setAmts] = useState<Record<string, string>>({ cash: "", upi: "", card: "" });
  const [key] = useState(newKey); // one idempotency key per dialog => double clicks / retries can't create two bills
  const [done, setDone] = useState<Bill | null>(null);
  const discount = { type: dtype, value: dtype === "none" ? "0" : dval || "0" };

  const pv = useQuery({ queryKey: ["bill-preview", orderId, dtype, dval], queryFn: () => api<BillPreview>("/bills/preview", { body: { order_id: orderId, discount } }), retry: false });
  const fin = useMutation({
    mutationFn: () => api<Bill>("/bills/finalize", { body: { order_id: orderId, discount, idempotency_key: key, ...(split ? { payments: parts.map(([m, a]) => ({ method: m, amount: a.toFixed(2) })) } : { payment_method: method }) } }),
    onSuccess: (b) => { setDone(b); qc.invalidateQueries(); toast.success(`Bill #${b.bill_number} saved`); },
    onError: (e: any) => toast.error(e.message),
  });
  const p = pv.data;
  const cents = (v: string) => Math.round((Number(v) || 0) * 100);
  const parts = METHODS.map((m) => [m, cents(amts[m]) / 100] as const).filter(([, a]) => a > 0);
  const paid = METHODS.reduce((s, m) => s + cents(amts[m]), 0);
  const remaining = p ? cents(p.grand_total) - paid : 0; // paise; must reach 0 to finalize
  const fillRest = (m: string) => setAmts((a) => ({ ...a, [m]: ((cents(a[m]) + remaining) / 100).toFixed(2).replace(/\.00$/, "") }));
  const payOk = !split || (p && remaining === 0 && parts.length > 0);

  if (done) return (
    <Modal open onClose={onClose} title="Bill finalized">
      <div className="flex flex-col items-center gap-3 py-4 text-center">
        <CheckCircle2 className="h-12 w-12 text-emerald-500" />
        <p className="text-lg font-semibold">Bill #{done.bill_number} — {money(done.grand_total)}</p>
        <p className="text-sm text-slate-500">Paid by {done.payments?.length > 1 ? done.payments.map((x) => `${x.method.toUpperCase()} ${money(x.amount)}`).join(" + ") : done.payment_method.toUpperCase()} · Table {done.table_number} is now free</p>
        <div className="mt-2 flex gap-2"><Link href={`/print/bill/${done.id}?auto=1`} target="_blank"><Button size="lg"><Printer className="h-5 w-5" />Print bill</Button></Link><Button size="lg" variant="secondary" onClick={onClose}>Done</Button></div>
      </div>
    </Modal>
  );

  return (
    <Modal open onClose={onClose} title={p ? `Bill — Table ${p.table_number}` : "Bill"} footer={<>
      <Button variant="secondary" onClick={onClose}>Back</Button>
      <Button size="lg" loading={fin.isPending} disabled={!p || pv.isError || !payOk} onClick={() => fin.mutate()}>Finalize · {p ? money(p.grand_total) : "…"}</Button></>}>
      {pv.isLoading ? <Skeleton className="h-48" /> : pv.isError && !p ? <ErrorState error={pv.error} retry={() => pv.refetch()} /> : p && (
        <div className="space-y-4">
          <ul className="divide-y divide-slate-100 text-sm">
            {p.items.map((i, n) => <li key={n} className="flex justify-between py-2"><span>{i.quantity} × {i.product_name}{p.gst_enabled && <span className="ml-1 text-xs text-slate-400">({Number(i.gst_rate)}%)</span>}</span><span className="tabular-nums">{money(i.line_total)}</span></li>)}
          </ul>
          <div className="grid grid-cols-[1fr_auto] items-end gap-2">
            <div><label className="mb-1 block text-sm font-medium" htmlFor="dtype">Discount</label>
              <div className="flex gap-2"><Select id="dtype" className="w-32" value={dtype} onChange={(e) => setDtype(e.target.value as any)}><option value="none">None</option><option value="amount">₹ Amount</option><option value="percent">% Percent</option></Select>
                {dtype !== "none" && <Input aria-label="Discount value" type="number" min={0} step="0.01" value={dval} onChange={(e) => setDval(e.target.value)} />}</div></div>
          </div>
          {pv.isError && <p role="alert" className="text-sm text-red-600">{(pv.error as Error).message}</p>}
          <dl className="space-y-1 rounded-lg bg-slate-50 p-3 text-sm tabular-nums">
            <Row l="Subtotal" v={money(p.subtotal)} />
            {Number(p.discount_amount) > 0 && <Row l="Discount" v={`− ${money(p.discount_amount)}`} />}
            {p.gst_enabled && <><Row l="Taxable amount" v={money(p.taxable_amount)} />
              {Number(p.igst) > 0 ? <Row l="IGST" v={money(p.igst)} /> : <><Row l="CGST" v={money(p.cgst)} /><Row l="SGST" v={money(p.sgst)} /></>}</>}
            <div className="flex justify-between border-t border-slate-200 pt-2 text-lg font-bold"><dt>Total</dt><dd>{money(p.grand_total)}</dd></div>
            {p.gst_enabled && p.tax_inclusive && <p className="text-xs text-slate-500">Prices are tax-inclusive.</p>}
          </dl>
          <div className="flex items-center justify-between"><span className="text-sm font-medium">Payment</span>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={split} onChange={(e) => setSplit(e.target.checked)} />Split payment (e.g. part cash, part online)</label></div>
          {!split ? <div role="radiogroup" aria-label="Payment method" className="grid grid-cols-3 gap-2">
            {METHODS.map((m) => <button key={m} role="radio" aria-checked={method === m} onClick={() => setMethod(m)} className={cn("h-12 rounded-lg border text-sm font-semibold uppercase", method === m ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 hover:bg-slate-50")}>{m}</button>)}
          </div> : <div className="space-y-2 rounded-lg border border-slate-200 p-3">
            {METHODS.map((m) => <div key={m} className="flex items-center gap-2"><span className="w-12 text-sm font-semibold uppercase">{m}</span>
              <Input aria-label={`${m} amount`} type="number" min={0} step="0.01" placeholder="0" value={amts[m]} onChange={(e) => setAmts({ ...amts, [m]: e.target.value })} />
              <Button type="button" size="sm" variant="secondary" disabled={remaining <= 0} onClick={() => fillRest(m)}>Rest</Button></div>)}
            <div className={cn("flex justify-between border-t border-slate-200 pt-2 text-sm font-semibold tabular-nums", remaining === 0 ? "text-emerald-700" : "text-red-600")}>
              <span>{remaining === 0 ? "Fully paid" : remaining > 0 ? "Still to collect" : "Over by"}</span><span>{remaining === 0 ? money(p.grand_total) : money((Math.abs(remaining) / 100).toFixed(2))}</span></div>
          </div>}
          <p className="text-xs text-slate-500">Payment methods are only recorded — no payment is processed by this app.</p>
        </div>
      )}
    </Modal>
  );
}
const Row = ({ l, v }: { l: string; v: string }) => <div className="flex justify-between"><dt className="text-slate-600">{l}</dt><dd>{v}</dd></div>;
