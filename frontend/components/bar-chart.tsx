// Dependency-free responsive bar chart for the sales trend: gridlines, value axis, hover tooltips.
const fmt = (n: number) => (n >= 100000 ? `₹${(n / 100000).toFixed(1)}L` : n >= 1000 ? `₹${(n / 1000).toFixed(1)}k` : `₹${Math.round(n)}`);
const day = (s: string) => { const d = new Date(s + "T00:00:00"); return isNaN(d.getTime()) ? s : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" }); };

export default function BarChart({ data }: { data: { label: string; value: number }[] }) {
  if (!data.length) return null;
  const max = Math.max(1, ...data.map((d) => d.value));
  const step = Math.ceil(data.length / 7); // at most ~7 x-axis labels
  return (
    <div className="flex gap-2">
      <div className="flex h-48 flex-col justify-between pb-6 text-right text-[11px] tabular-nums text-slate-400" aria-hidden>
        <span>{fmt(max)}</span><span>{fmt(max / 2)}</span><span>₹0</span>
      </div>
      <div className="min-w-0 flex-1" role="img" aria-label="Sales by day">
        <div className="relative flex h-48 items-end justify-center gap-1 border-b border-slate-200 pb-0 sm:gap-1.5" style={{ height: "10.5rem" }}>
          <div className="pointer-events-none absolute inset-x-0 top-0 border-t border-dashed border-slate-100" />
          <div className="pointer-events-none absolute inset-x-0 top-1/2 border-t border-dashed border-slate-100" />
          {data.map((d, i) => (
            <div key={i} className="group relative flex h-full min-w-0 max-w-20 flex-1 items-end" title={`${day(d.label)}: ₹${d.value.toFixed(2)}`}>
              <div className="w-full rounded-t-md bg-gradient-to-t from-brand-600 to-brand-500 transition group-hover:from-brand-700 group-hover:to-brand-600" style={{ height: `${Math.max((d.value / max) * 100, d.value > 0 ? 2 : 0.5)}%` }} />
              <span className="pointer-events-none absolute -top-6 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded bg-slate-900 px-1.5 py-0.5 text-[11px] text-white group-hover:block">{fmt(d.value)}</span>
            </div>))}
        </div>
        <div className="mt-1.5 flex justify-center gap-1 sm:gap-1.5">
          {data.map((d, i) => <span key={i} className="min-w-0 max-w-20 flex-1 truncate text-center text-[11px] text-slate-500">{i % step === 0 ? day(d.label) : ""}</span>)}
        </div>
      </div>
    </div>
  );
}
