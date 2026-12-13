import { Check, ChefHat, PackageCheck } from "lucide-react";

const rows = [
  { cls: "demo-a", name: "Paneer Chilli", qty: 1, price: "220.00" },
  { cls: "demo-b", name: "Butter Naan", qty: 4, price: "160.00" },
  { cls: "demo-c", name: "Cold Coffee", qty: 2, price: "180.00" },
];

/** Looping "bill being made" animation for the landing page. Pure CSS, no images, respects reduced-motion. */
export default function HeroBilling() {
  return (
    <div className="relative mx-auto w-full max-w-md" aria-hidden>
      <div className="absolute -inset-6 -z-10 rounded-[2.5rem] bg-gradient-to-br from-brand-100 via-white to-amber-100 blur-2xl" />

      <div className="demo-float absolute -top-4 left-6 z-10 flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold shadow-lg">
        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-100 text-rose-600"><ChefHat className="h-4 w-4" /></span>Sent to kitchen
      </div>
      <div className="demo-float absolute -bottom-2 -right-2 z-10 flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold shadow-lg [animation-delay:1.5s] sm:-right-5">
        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-100 text-violet-600"><PackageCheck className="h-4 w-4" /></span>Parcel P-12 ready
      </div>

      <div className="rounded-3xl border border-slate-200 bg-white p-5 pt-8 shadow-2xl">
        <div className="flex items-center justify-between border-b border-dashed border-slate-200 pb-3">
          <div><p className="text-xs font-medium uppercase tracking-wide text-slate-400">Table 5</p><p className="text-lg font-bold text-slate-900">Bill #1043</p></div>
          <span className="demo-pulse rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">● Live</span>
        </div>
        <ul className="min-h-36 space-y-2.5 py-4 text-sm">
          {rows.map((r) => (
            <li key={r.name} className={`${r.cls} flex items-center justify-between`}>
              <span className="flex items-center gap-2"><span className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-100 text-xs font-bold text-slate-600">{r.qty}×</span><span className="font-medium text-slate-800">{r.name}</span></span>
              <span className="tabular-nums text-slate-700">₹{r.price}</span>
            </li>))}
        </ul>
        <div className="demo-d space-y-1 border-t border-dashed border-slate-200 pt-3 text-sm text-slate-500">
          <div className="flex justify-between"><span>Subtotal</span><span className="tabular-nums">₹560.00</span></div>
          <div className="flex justify-between"><span>CGST 2.5% + SGST 2.5%</span><span className="tabular-nums">₹28.00</span></div>
          <div className="flex items-end justify-between pt-1 text-slate-900"><span className="font-semibold">Total</span><span className="text-3xl font-extrabold tabular-nums text-brand-700">₹588</span></div>
        </div>
        <div className="relative mt-4 h-12">
          <div className="demo-e absolute left-1/2 top-0 -ml-24 flex items-center gap-1.5 rounded-lg border-2 border-emerald-500 px-4 py-2 text-sm font-extrabold uppercase tracking-wide text-emerald-600"><Check className="h-5 w-5" />Paid via UPI</div>
        </div>
      </div>

      <div className="demo-f mx-auto -mt-1 flex w-52 items-center justify-center gap-2 rounded-b-xl bg-slate-900 py-2 text-xs font-medium text-white shadow-lg">🖨️ Printing 80mm receipt…</div>
    </div>
  );
}
