import { cn } from "@/lib/utils";

type Status = "available" | "occupied" | "bill_pending";

const palette: Record<Status, { top: string; edge: string; chair: string; chairEdge: string; glow: string }> = {
  available: { top: "linear-gradient(145deg,#6ee7b7,#10b981)", edge: "#047857", chair: "#d1fae5", chairEdge: "#6ee7b7", glow: "rgba(16,185,129,.35)" },
  occupied: { top: "linear-gradient(145deg,#fcd34d,#f59e0b)", edge: "#b45309", chair: "#fef3c7", chairEdge: "#fcd34d", glow: "rgba(245,158,11,.4)" },
  bill_pending: { top: "linear-gradient(145deg,#fda4af,#f43f5e)", edge: "#be123c", chair: "#ffe4e6", chairEdge: "#fda4af", glow: "rgba(244,63,94,.4)" },
};

/** Picks a table shape from seat count: 1-2 round, 3-4 square, 5-6 rectangle, 7+ long banquet. */
function layout(seats: number) {
  const n = Math.max(1, Math.min(seats, 12));
  if (n <= 2) return { shape: "round" as const, top: 0, bottom: 0, left: n >= 1 ? 1 : 0, right: n === 2 ? 1 : 0 };
  if (n <= 4) return { shape: "square" as const, top: 1, bottom: 1, left: n >= 3 ? 1 : 0, right: n === 4 ? 1 : 0 };
  const ends = n <= 6 ? (n === 5 ? 1 : 2) : 2;
  const rest = n - ends;
  const top = Math.ceil(rest / 2), bottom = Math.floor(rest / 2);
  return { shape: n <= 6 ? ("rect" as const) : ("long" as const), top, bottom, left: ends >= 1 ? 1 : 0, right: ends === 2 ? 1 : 0 };
}

export default function TableVisual({ number, seats, status, className }: { number: string; seats: number; status: Status; className?: string }) {
  const c = palette[status] ?? palette.available;
  const l = layout(seats);
  const size = { round: "h-[68px] w-[68px] rounded-full", square: "h-[72px] w-[72px] rounded-2xl", rect: "h-[72px] w-[116px] rounded-3xl", long: "h-[72px] w-[160px] rounded-3xl" }[l.shape];
  const gap = l.shape === "long" ? "gap-4" : l.shape === "rect" ? "gap-5" : "gap-3";
  const hChair = (i: number, flip: boolean) => (
    <span key={i} className={cn("h-3 w-6 border", flip ? "rounded-b-lg" : "rounded-t-lg")} style={{ background: c.chair, borderColor: c.chairEdge }} />
  );
  const vChair = (left: boolean) => (
    <span className={cn("h-6 w-3 border", left ? "rounded-l-lg" : "rounded-r-lg")} style={{ background: c.chair, borderColor: c.chairEdge }} />
  );
  return (
    <div className={cn("flex flex-col items-center gap-[3px] transition-transform duration-300 group-hover:scale-105", className)} aria-hidden>
      <div className={cn("flex", gap)}>{Array.from({ length: l.top }, (_, i) => hChair(i, false))}</div>
      <div className="flex items-center gap-[3px]">
        {l.left ? vChair(true) : <span className="w-3" />}
        <div className={cn("relative flex items-center justify-center", size)}
          style={{ background: c.top, boxShadow: `0 6px 0 ${c.edge}, 0 14px 22px ${c.glow}, inset 0 2px 0 rgba(255,255,255,.55)` }}>
          <span className="absolute inset-1.5 rounded-[inherit] border border-white/40" />
          <span className="relative max-w-[80%] truncate text-xl font-extrabold text-white drop-shadow-[0_1px_2px_rgba(0,0,0,.35)]">{number}</span>
        </div>
        {l.right ? vChair(false) : <span className="w-3" />}
      </div>
      <div className={cn("mt-1.5 flex", gap)}>{Array.from({ length: l.bottom }, (_, i) => hChair(i, true))}</div>
    </div>
  );
}
