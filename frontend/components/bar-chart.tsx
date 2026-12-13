// Dependency-free responsive bar chart (SVG) for the sales overview.
export default function BarChart({ data }: { data: { label: string; value: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  const w = 100 / Math.max(1, data.length);
  if (!data.length) return null;
  return (
    <div>
      <svg viewBox="0 0 100 40" preserveAspectRatio="none" className="h-44 w-full" role="img" aria-label="Sales by day">
        {data.map((d, i) => {
          const h = (d.value / max) * 36;
          return <rect key={i} x={i * w + w * 0.15} y={40 - h} width={w * 0.7} height={Math.max(h, d.value > 0 ? 0.6 : 0.2)} rx="0.6" className="fill-brand-500"><title>{`${d.label}: ₹${d.value.toFixed(2)}`}</title></rect>;
        })}
      </svg>
      <div className="mt-1 flex justify-between text-xs text-slate-500"><span>{data[0].label}</span><span>{data[data.length - 1].label}</span></div>
    </div>
  );
}
