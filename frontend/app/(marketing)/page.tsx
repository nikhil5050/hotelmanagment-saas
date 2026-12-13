import Link from "next/link";
import { Check, FileText, Receipt, ShieldCheck, Table2, BarChart3, Printer } from "lucide-react";

const features = [
  { icon: Table2, t: "Table & order management", d: "See every table at a glance. Add items to a running order any time." },
  { icon: Receipt, t: "GST-ready billing", d: "CGST/SGST/IGST, discounts, inclusive or exclusive pricing — calculated on the server." },
  { icon: Printer, t: "80mm thermal receipts", d: "Print or reprint any bill from your browser to a standard thermal printer." },
  { icon: BarChart3, t: "Sales reports", d: "Daily, weekly and monthly sales, payment split, top items, CSV export." },
  { icon: ShieldCheck, t: "Private by design", d: "Every restaurant's data is isolated. Your history is never deleted." },
  { icon: FileText, t: "Simple pricing", d: "Monthly or yearly. Pay by UPI, bank transfer or cash — no online checkout." },
];

const plans = [
  { n: "Monthly", price: "₹999", per: "/ month", note: "Pay month to month. Cancel any time.", best: false, save: "" },
  { n: "Yearly", price: "₹9,999", per: "/ year", note: "Works out to about ₹833 a month.", best: true, save: "save ₹1,989" },
];
const included = ["Unlimited tables, orders & bills", "GST billing & 80mm receipts", "Reports & CSV export", "Email support"];

export default function Home() {
  return (
    <div className="bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <span className="text-xl font-bold text-brand-700">TableTurn</span>
        <nav className="flex items-center gap-3 text-sm"><a href="#pricing" className="hidden text-slate-600 sm:block">Pricing</a><Link href="/login" className="rounded-lg px-3 py-2 font-medium text-slate-700 hover:bg-slate-100">Sign in</Link><Link href="/register" className="rounded-lg bg-brand-600 px-4 py-2 font-medium text-white hover:bg-brand-700">Start free trial</Link></nav>
      </header>
      <section className="mx-auto max-w-4xl px-4 py-16 text-center sm:py-24">
        <h1 className="text-4xl font-bold tracking-tight sm:text-6xl">Run your restaurant floor <span className="text-brand-600">faster</span>.</h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-slate-600">Take orders by table, add items as customers ask, and print an accurate GST bill in seconds. Built for busy hours.</p>
        <div className="mt-8 flex justify-center gap-3"><Link href="/register" className="rounded-lg bg-brand-600 px-6 py-3 font-medium text-white hover:bg-brand-700">Start free trial</Link><Link href="/login" className="rounded-lg border border-slate-300 px-6 py-3 font-medium hover:bg-slate-50">Sign in</Link></div>
      </section>
      <section className="mx-auto grid max-w-6xl gap-6 px-4 pb-20 sm:grid-cols-2 lg:grid-cols-3">
        {features.map((f) => (
          <div key={f.t} className="rounded-xl border border-slate-200 p-5"><f.icon className="h-6 w-6 text-brand-600" aria-hidden /><h3 className="mt-3 font-semibold">{f.t}</h3><p className="mt-1 text-sm text-slate-600">{f.d}</p></div>
        ))}
      </section>
      <section id="pricing" className="bg-slate-50 py-20">
        <div className="mx-auto max-w-4xl px-4 text-center">
          <h2 className="text-3xl font-bold">Simple pricing</h2>
          <p className="mt-2 text-slate-600">Start with a free trial. Renew by paying us directly — we activate your plan after verifying payment.</p>
          <div className="mt-12 grid gap-6 sm:grid-cols-2">
            {plans.map((x) => (
              <div key={x.n} className={`relative rounded-2xl bg-white p-6 text-left shadow-sm sm:p-8 ${x.best ? "border-2 border-brand-600 shadow-lg" : "border border-slate-200"}`}>
                {x.best && <span className="absolute -top-3 left-6 rounded-full bg-brand-600 px-3 py-1 text-xs font-semibold text-white">Best value · {x.save}</span>}
                <h3 className="text-lg font-semibold">{x.n}</h3>
                <p className="mt-3 flex items-baseline gap-1"><span className="text-4xl font-bold tracking-tight">{x.price}</span><span className="text-slate-500">{x.per}</span></p>
                <p className="mt-1 text-sm text-slate-500">{x.note}</p>
                <ul className="mt-6 space-y-2.5 text-sm">{included.map((i) => <li key={i} className="flex gap-2"><Check className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />{i}</li>)}</ul>
                <Link href="/register" className={`mt-8 block rounded-lg py-3 text-center font-medium ${x.best ? "bg-brand-600 text-white hover:bg-brand-700" : "border border-slate-300 text-slate-800 hover:bg-slate-50"}`}>Start 14-day free trial</Link>
              </div>
            ))}
          </div>
          <p className="mt-6 text-xs text-slate-500">No card needed to start. Pay by UPI or bank transfer when your trial ends — we activate your plan after verifying payment.</p>
        </div>
      </section>
      <footer className="py-8 text-center text-sm text-slate-500">© {new Date().getFullYear()} TableTurn</footer>
    </div>
  );
}
