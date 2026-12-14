import Link from "next/link";
import { Check, ChefHat, FileText, LayoutDashboard, PackageCheck, Receipt, ShieldCheck, Table2, BarChart3, Printer } from "lucide-react";
import HeroBilling from "@/components/hero-billing";

const features = [
  { icon: ChefHat, t: "Live kitchen screen", d: "Every order lands on the kitchen display instantly. Chefs mark dishes preparing, ready and served." },
  { icon: PackageCheck, t: "Parcels with tokens", d: "Takeaway orders get a token like P-12, an optional packing charge and a ready-for-pickup alert." },
  { icon: LayoutDashboard, t: "Live dashboard", d: "Tables in use, orders cooking, parcels waiting and today's sales — all on one screen." },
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
      <section className="relative overflow-hidden">
        <div className="absolute inset-x-0 top-0 -z-10 h-full bg-[radial-gradient(60%_50%_at_20%_0%,var(--color-brand-100),transparent),radial-gradient(40%_40%_at_90%_10%,#fef3c7,transparent)]" />
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-14 sm:py-20 lg:grid-cols-2">
          <div className="text-center lg:text-left">
            <span className="inline-flex items-center gap-2 rounded-full border border-brand-100 bg-white/80 px-3 py-1 text-xs font-semibold text-brand-700 shadow-sm"><span className="h-2 w-2 rounded-full bg-brand-500" />Billing, kitchen and parcels in one app</span>
            <h1 className="mt-5 text-4xl font-extrabold tracking-tight sm:text-6xl">Bill in seconds. <span className="bg-gradient-to-r from-brand-600 to-emerald-500 bg-clip-text text-transparent">Serve faster.</span></h1>
            <p className="mx-auto mt-5 max-w-xl text-lg text-slate-600 lg:mx-0">Take orders by table, send them to the kitchen live, handle parcels with tokens, and print an accurate GST bill the moment the customer is ready to pay.</p>
            <div className="mt-8 flex flex-wrap justify-center gap-3 lg:justify-start"><Link href="/register" className="rounded-xl bg-brand-600 px-6 py-3 font-semibold text-white shadow-lg shadow-brand-600/25 transition hover:-translate-y-0.5 hover:bg-brand-700">Start 14-day free trial</Link><Link href="/login" className="rounded-xl border border-slate-300 bg-white px-6 py-3 font-semibold transition hover:bg-slate-50">Sign in</Link></div>
            <ul className="mt-6 flex flex-wrap justify-center gap-x-5 gap-y-1 text-sm text-slate-500 lg:justify-start">{["No card needed", "GST-ready", "Works on phone & tablet"].map((x) => <li key={x} className="flex items-center gap-1.5"><Check className="h-4 w-4 text-brand-600" aria-hidden />{x}</li>)}</ul>
          </div>
          <HeroBilling />
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-4 pb-20"><h2 className="mb-8 text-center text-3xl font-bold">Everything your restaurant floor needs</h2><div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {features.map((f) => (
          <div key={f.t} className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:-translate-y-1 hover:border-brand-500/40 hover:shadow-lg"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600"><f.icon className="h-6 w-6" aria-hidden /></span><h3 className="mt-4 font-semibold">{f.t}</h3><p className="mt-1 text-sm text-slate-600">{f.d}</p></div>
        ))}
      </div></section>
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
      <footer className="pt-8 pb-[calc(2rem+var(--hud,0px))] text-center text-sm text-slate-500">© {new Date().getFullYear()} TableTurn</footer>
    </div>
  );
}
